`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  data;
  wire match_ref, match_dut, nm_ref, nm_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(nm_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(nm_dut));

  integer errors = 0, samples = 0, hit_m = 0, hit_n = 0;
  reg chk_en = 0;
  function automatic bit mism(input [1:0] r, input [1:0] d);
    integer i;
    begin
      mism = 0;
      for (i = 0; i < 2; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) mism = 1;
    end
  endfunction
  task automatic compare;
    if (chk_en) begin
      samples++;
      if (mism({match_ref, nm_ref}, {match_dut, nm_dut})) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data=%b match ref=%b dut=%b not_match ref=%b dut=%b", $time, rst_n, data, match_ref, match_dut, nm_ref, nm_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9 (reset is ASYNCHRONOUS per the prompt: reset events are also sampled right after they happen)
  always @(posedge clk) begin #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en) begin if (match_ref === 1'b1) hit_m++; if (nm_ref === 1'b1) hit_n++; end

  // ---------------- stimulus helpers: data changes at posedge+2; rst_n changes at +2 or (late) +7 ----------------
  task automatic stepx(input r_n, input d, input late);
    begin
      @(posedge clk); #2; data = d;
      if (late && r_n !== rst_n) begin #5 rst_n = r_n; #1 compare; end
      else rst_n = r_n;
    end
  endtask
  task automatic step(input r_n, input d);
    stepx(r_n, d, 0);
  endtask
  task automatic glitch;                                  // reset pulse entirely between two edges (rst_n was 1)
    begin
      @(posedge clk); #2; data = $urandom; rst_n = 0;
      #1 compare; #4 rst_n = 1; #1 compare;
    end
  endtask
  task automatic bits(input [63:0] v, input integer n);  // n bits, MSB first, reset inactive
    integer i;
    for (i = n - 1; i >= 0; i = i - 1) step(1, v[i]);
  endtask
  task automatic rst(input integer n);
    repeat (n) step(0, $urandom);
  endtask
  task automatic rst_late(input integer n);               // asserted at +7 of the first cycle
    begin
      stepx(0, $urandom, 1);
      repeat (n - 1) step(0, $urandom);
    end
  endtask
  task automatic rst_mode(input integer mode, input integer n);   // 0: at +2, 1: late (+7), 2: glitch between edges
    case (mode)
      0: rst(n);
      1: rst_late(n);
      default: glitch;
    endcase
  endtask
  task automatic rnd(input integer n, input integer p1);
    repeat (n) step(1, ($urandom % 100) < p1);
  endtask
  task automatic group(input [5:0] g);  bits(g, 6); endtask

  localparam [5:0] T = 6'b011100;

  task automatic token;
    reg [5:0] g;
    integer r, i, k;
    begin
      r = $urandom % 32; g = $urandom; i = $urandom % 6;
      case (r)
        0, 1, 2, 3, 4, 5: group(T);                                      // good group
        6, 7, 8, 9, 10, 11: begin g = T; g[i] = ~g[i]; group(g); end     // one bit wrong at position i
        12, 13: begin g = T; g[i] = ~g[i]; k = (i + 1 + $urandom % 5) % 6; g[k] = ~g[k]; group(g); end
        14, 15: group(g);                                                // random group
        16: begin g = {~T[5], g[4:0]}; group(g); end                      // first bit wrong
        17: begin group(T); group(T); group(T); end
        18: begin group(6'b001110); group(6'b101110); group(6'b110011); end   // shifted copies of the target
        19: begin k = 1 + $urandom % 5; bits(g, k); bits(T, 6); bits(g, 6 - k); end   // unaligned occurrence (offset k)
        20, 21: begin k = $urandom % 7; bits(T, k); rst_mode($urandom % 3, 1 + $urandom % 3); bits(T, 6 - k); group(T); end  // reset inside a group
        22: begin group(T); rst_mode($urandom % 3, 1 + $urandom % 2); group(T); end // reset while the match pulse is up / starting
        23: begin g = T; g[i] = ~g[i]; group(g); step(1, $urandom); rst_mode($urandom % 3, 1 + $urandom % 2); end  // reset during not_match pulse
        24: begin k = 1 + $urandom % 5; bits(g, k); rst_mode($urandom % 3, 1 + $urandom % 4); group(T); end
        25: rnd(1 + $urandom % 20, 50);
        26: rnd(1 + $urandom % 20, 70);
        27: rnd(1 + $urandom % 20, 30);
        28: begin rst(1 + $urandom % 4); group(T); end
        29: begin group(T); group(~T); group(T ^ 6'b000001); end
        30: begin bits(T, $urandom % 7); glitch; bits(T, $urandom % 7); end
        default: begin group(6'b000000); group(6'b111111); group(6'b010101); end
      endcase
    end
  endtask

  integer ii, jj, kk;
  initial begin
    rst_n = 0; data = 0;
    rst(3);
    chk_en = 1;
    // ---- all 64 group values, back to back, three orders ----
    for (ii = 0; ii < 64; ii = ii + 1) group(ii[5:0]);
    for (ii = 63; ii >= 0; ii = ii - 1) group(ii[5:0]);
    for (ii = 0; ii < 64; ii = ii + 1) begin group(T); group(ii[5:0]); end
    // good / bad groups in a row
    for (ii = 0; ii < 6; ii = ii + 1) group(T);
    for (ii = 0; ii < 6; ii = ii + 1) group(6'b111111);
    for (ii = 0; ii < 6; ii = ii + 1) begin group(T); group(~T); end
    // bit-position of the first error, every position, then a good group right after
    for (ii = 0; ii < 6; ii = ii + 1) begin group(T ^ (6'b1 << ii)); group(T); end
    // sliding occurrences not aligned with the group boundary
    for (ii = 1; ii < 6; ii = ii + 1) begin bits(6'b101010, ii); bits(T, 6); bits(6'b101010, 6 - ii); end
    for (ii = 1; ii < 6; ii = ii + 1) begin rst(1); bits(6'b101010, ii); bits(T, 6); bits(T, 6); end
    // ---- reset in the middle of a group at every offset (0..6 bits already received), 3 timings, 1..3 cycles ----
    for (ii = 0; ii <= 6; ii = ii + 1)
      for (jj = 0; jj < 3; jj = jj + 1)
        for (kk = 1; kk <= 3; kk = kk + 1) begin
          group(T); bits(T, ii); rst_mode(jj, kk); bits(T, 6 - ii); group(T); group(6'b110000); group(T);
        end
    for (ii = 0; ii <= 6; ii = ii + 1)
      for (jj = 0; jj < 3; jj = jj + 1) begin
        group(T); bits(6'b101011, ii); rst_mode(jj, 1); group(6'b100000); group(T); rnd(5, 50); group(T);
      end
    // reset during / right before / right after the result pulse
    for (ii = 0; ii < 3; ii = ii + 1)
      for (jj = 0; jj < 4; jj = jj + 1) begin
        bits(T, 5); step(1, 0); rst_mode(ii, 1 + jj); group(T); group(T ^ 6'b000100);
        bits(T ^ 6'b000010, 5); step(1, 1); rst_mode(ii, 1 + jj); group(T);
        bits(T, 5); rst_mode(ii, 1 + jj); step(1, 0); group(T);
      end
    rst(5); group(T); rst(1); group(T);
    // ---- constrained random ----
    for (kk = 0; kk < 3500; kk = kk + 1) token;
    for (kk = 0; kk < 2000; kk = kk + 1) step(($urandom % 30) != 0, ($urandom % 100) < 50);
    // random groups, no resets
    for (kk = 0; kk < 1500; kk = kk + 1) group($urandom);
    rnd(20, 50);
    @(posedge clk); #9;
    $finish;
  end

  final begin
    $display("info: ref match cycles = %0d, not_match cycles = %0d", hit_m, hit_n);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule

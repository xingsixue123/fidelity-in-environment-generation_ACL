`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  data;
  wire match_ref, nmatch_ref, match_dut, nmatch_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(nmatch_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(nmatch_dut));

  integer errors  = 0;
  integer samples = 0;

  function automatic bit same(input [1:0] r, input [1:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 2; i = i + 1)
        if ((r[i] === 1'b0 || r[i] === 1'b1) && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({match_ref, nmatch_ref}, {match_dut, nmatch_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b data=%b ref=%b%b dut=%b%b", $time, rst_n, data, match_ref, nmatch_ref, match_dut, nmatch_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then drive inputs at +2
  task automatic step(input r, input x);
    begin
      @(posedge clk); #2;
      rst_n = r; data = x;
    end
  endtask

  // asynchronous reset pulse that does not cover any clock edge (low at +2 .. +6)
  task automatic glitch(input x);
    begin
      @(posedge clk); #2;
      data = x; rst_n = 1'b0;
      #4 rst_n = 1'b1;
    end
  endtask

  // send n bits of v, MSB (= first received bit) first
  task automatic feed(input [31:0] v, input integer n);
    integer i;
    begin
      for (i = n - 1; i >= 0; i = i - 1) step(1'b1, v[i]);
    end
  endtask

  localparam [5:0] PAT = 6'b011100;

  reg [31:0] seed = 32'h5EED_0003;
  integer k, j, g, run;
  reg [31:0] rnd;
  reg [5:0] gv;

  initial begin
    rst_n = 1'b0; data = 1'b0;
    step(1'b0, 1'b1); step(1'b0, 1'b0); step(1'b0, 1'b1);

    // every 6-bit group once, in order (continuous stream, groups aligned to reset release)
    for (g = 0; g < 64; g = g + 1) feed(g, 6);
    // and in reverse order, and in a scrambled order
    for (g = 63; g >= 0; g = g - 1) feed(g, 6);
    for (g = 0; g < 64; g = g + 1) feed((g * 37 + 11) & 63, 6);
    // consecutive matching groups, match / mismatch alternating
    feed(PAT, 6); feed(PAT, 6); feed(PAT, 6); feed(6'b111111, 6); feed(PAT, 6); feed(6'b000000, 6); feed(PAT, 6);
    // single-bit near misses (flip bit k) between matches
    for (k = 0; k < 6; k = k + 1) begin feed(PAT, 6); feed(PAT ^ (6'd1 << k), 6); feed(PAT, 6); end
    // pattern misaligned with the group boundary (shifted by 1..5 bits, also overlapping repeats)
    for (k = 1; k < 6; k = k + 1) begin
      feed(k[0], k); feed(PAT, 6); feed(PAT, 6); feed(6'b0, 6 - k); feed(PAT, 6); feed(PAT, 6);
    end
    feed(12'b0111_0001_1100, 12); feed(18'b01110011100111001, 18);

    // reset in the middle of a group (after k bits), then a group that must be aligned to the reset
    for (k = 1; k < 6; k = k + 1) begin
      feed(PAT, 6);
      feed(PAT >> (6 - k), k);              // first k bits of a pattern group
      step(1'b0, PAT[5 - k]);                // 1-cycle reset
      feed(PAT, 6); feed(PAT, 6); feed(6'b101010, 6);
      step(1'b1, 1'b0);
    end
    // reset with several cycles, input toggling
    for (k = 1; k < 6; k = k + 1) begin
      feed(6'b110011, 6);
      feed(3'b101, k % 4);
      step(1'b0, 1'b1); step(1'b0, 1'b0); step(1'b0, 1'b1);
      feed(PAT, 6); feed(6'b011101, 6);
    end
    // asynchronous glitch resets inside a group
    for (k = 1; k < 6; k = k + 1) begin
      feed(PAT, 6);
      feed(PAT >> (6 - k), k);
      glitch(PAT[5 - k]);
      feed(PAT, 6); feed(6'b111000, 6); feed(PAT, 6);
    end
    // reset asserted in every cycle of a group and in the cycle in which the outputs pulse
    for (k = 0; k < 8; k = k + 1) begin
      for (j = 0; j < 2; j = j + 1) begin
        feed(PAT, 6);                      // fresh alignment
        if (k > 0) feed(j ? PAT : 6'b100001, k > 6 ? 6 : k);
        // now at position k mod 6; assert reset for 1 cycle (also when the previous group just finished)
        if (j) step(1'b0, 1'b0); else glitch(1'b1);
        feed(PAT, 6); feed(6'b001110, 6);
      end
    end
    // reset asserted exactly while match / not_match is high (outputs must drop immediately)
    for (j = 0; j < 4; j = j + 1) begin
      feed(PAT, 6);                    // outputs: match now high in the cycle after this
      step(1'b0, 1'b1); step(1'b1, 1'b0);
      feed(6'b111111, 6);              // not_match high next
      step(1'b0, 1'b0); step(1'b1, 1'b1);
      feed(PAT, 6); glitch(1'b0); feed(PAT, 6);
      feed(6'b111111, 6); glitch(1'b0); feed(PAT, 6);
    end
    // quick reset toggling
    for (k = 0; k < 6; k = k + 1) begin
      step(1'b0, 1'b1); step(1'b1, 1'b0); step(1'b0, 1'b0); step(1'b1, 1'b1); feed(PAT, 6); feed(PAT, 6);
    end

    // constrained random
    for (k = 0; k < 3500; k = k + 1) begin
      rnd = $random(seed);
      case (rnd[3:0])
        4'd0, 4'd1, 4'd2, 4'd3: feed(PAT, 6);
        4'd4, 4'd5:             feed(PAT ^ (6'd1 << (rnd[10:8] % 6)), 6);
        4'd6:                   feed(rnd[9:4], 6);
        4'd7:                   feed(rnd[7:4], 1 + rnd[11:10] + rnd[13:12]);       // odd lengths shift the alignment
        4'd8:                   begin step(1'b0, rnd[7]); if (rnd[8]) step(1'b0, rnd[9]); end
        4'd9:                   if (rnd[4]) glitch(rnd[5]);
        default:                begin
                                  run = 1 + rnd[7:4] % 6;
                                  for (j = 0; j < run; j = j + 1) step(1'b1, $random(seed));
                                end
      endcase
    end
    for (k = 0; k < 3000; k = k + 1) begin
      rnd = $random(seed);
      step((rnd[7:0] != 8'd0), rnd[8]);
      if (rnd[7:0] == 8'd0 && rnd[9]) glitch(rnd[10]);
    end
    step(1'b1, 1'b0); step(1'b1, 1'b0); step(1'b1, 1'b0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin
    #50_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

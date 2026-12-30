`timescale 1ns/1ps
`default_nettype wire
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  data, data_valid;
  wire match_ref, match_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));

  integer errors = 0, samples = 0, hits = 0;
  reg chk_en = 0;
  reg blank  = 0;   // rst_n re-asserted between clock edges: the prompt does not say sync/async -> do not compare until the next edge
  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (match_ref !== 1'bx && match_ref !== 1'bz && match_ref !== match_dut) begin
        errors++;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b data=%b valid=%b match ref=%b dut=%b", $time, rst_n, data, data_valid, match_ref, match_dut);
      end
    end
  endtask
  // 4 sample points per cycle: posedge+1, +3, negedge+1 (+6), +9
  always @(posedge clk) begin blank = 0; #1 compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end
  always @(posedge clk) if (chk_en && match_ref === 1'b1) hits++;

  // ---------------- stimulus helpers: inputs change at posedge+2 ----------------
  reg prev_rst = 0;
  task automatic step(input r_n, input d, input v);
    begin
      @(posedge clk); #2;
      if (prev_rst && !r_n) blank = 1;
      prev_rst = r_n;
      rst_n = r_n; data = d; data_valid = v;
    end
  endtask
  task automatic vb(input d);              step(1, d, 1); endtask       // one valid bit
  task automatic inv(input integer n);     repeat (n) step(1, $urandom, 0); endtask   // n invalid cycles, random data
  task automatic inv_d(input integer n, input d); repeat (n) step(1, d, 0); endtask
  task automatic rst(input integer n);     repeat (n) step(0, $urandom, $urandom); endtask
  // n valid bits (MSB first); before each bit and after the last one, insert 0..2 invalid cycles with probability pg %
  task automatic gbits(input [63:0] v, input integer n, input integer pg);
    integer i;
    begin
      for (i = n - 1; i >= 0; i = i - 1) begin
        if (($urandom % 100) < pg) inv(1 + $urandom % 2);
        vb(v[i]);
      end
      if (($urandom % 100) < pg) inv(1 + $urandom % 2);
    end
  endtask
  task automatic vbits(input [63:0] v, input integer n);  gbits(v, n, 0); endtask
  task automatic rnd(input integer n, input integer pv, input integer p1);   // random (data, valid) pairs
    repeat (n) step(1, ($urandom % 100) < p1, ($urandom % 100) < pv);
  endtask

  // de Bruijn (prefer-one) linear sequence: every n-bit window occurs exactly once
  reg db   [0:4200];
  reg seen [0:4095];
  task automatic build_db(input integer n);
    integer i, w, w1;
    begin
      for (i = 0; i < (1 << n); i = i + 1) seen[i] = 0;
      for (i = 0; i < n; i = i + 1) db[i] = 0;
      w = 0; seen[0] = 1;
      for (i = n; i < (1 << n) + n - 1; i = i + 1) begin
        w1 = ((w << 1) | 1) & ((1 << n) - 1);
        if (!seen[w1]) begin db[i] = 1; w = w1; end
        else begin db[i] = 0; w = (w << 1) & ((1 << n) - 1); end
        seen[w] = 1;
      end
    end
  endtask
  task automatic play_db(input integer n, input integer pg);
    integer i;
    for (i = 0; i < (1 << n) + n - 1; i = i + 1) begin
      if (($urandom % 100) < pg) inv(1 + $urandom % 3);
      vb(db[i]);
    end
  endtask

  task automatic token;
    reg [15:0] w;
    integer r, i, k, pg;
    begin
      r = $urandom % 32;
      pg = (($urandom % 3) == 0) ? 0 : (($urandom % 2) ? 30 : 70);
      case (r)
        0, 1, 2, 3, 4: gbits(4'b0110, 4, pg);                                  // clean occurrence (gaps anywhere)
        5, 6: begin gbits(4'b0110, 4, pg); gbits(4'b0110, 4, pg); end           // back to back
        7: begin gbits(7'b0110110, 7, pg); end                                  // shared 0: second occurrence must NOT fire
        8: begin gbits(8'b0110_0110, 8, pg); end
        9: begin gbits(4'b0110, 4, pg); gbits(3'b110, 3, pg); gbits(4'b0110, 4, pg); end
        10, 11: begin i = $urandom % 4; w = 4'b0110; w[i] = ~w[i]; gbits(w, 4, pg); end   // one wrong bit
        12: begin gbits(5'b01110, 5, pg); gbits(5'b01010, 5, pg); gbits(5'b00110, 5, pg); end
        13: begin gbits(3'b011, 3, 0); inv_d(1 + $urandom % 3, 0); vb(0); end   // invalid 0s must not complete the pattern
        14: begin gbits(2'b01, 2, 0); inv_d(1 + $urandom % 3, 1); vb(1); vb(0); end
        15: begin gbits(4'b0110, 4, 0); step(1, 0, 0); end                       // pulse then invalid 0
        16: begin gbits(4'b0110, 4, 0); step(1, 1, 0); end
        17: begin gbits(4'b0110, 4, 0); vb(0); gbits(3'b110, 3, pg); end         // 0 right after the pulse starts a new sequence
        18: begin gbits(4'b0110, 4, 0); vb(1); gbits(4'b0110, 4, pg); end
        19: begin k = $urandom % 5; gbits(4'b0110 >> (4 - k), k, pg); rst(1 + $urandom % 3); gbits(4'b0110, 4 - k, pg); end   // reset inside a sequence
        20: begin gbits(4'b0110, 4, 0); rst(1 + $urandom % 2); rnd(3, 70, 50); end   // reset right after / during the pulse
        21: begin gbits(3'b011, 3, 0); step(0, 0, 1); gbits(4'b0110, 4, pg); end     // final 0 is presented during reset
        22: rst(1 + $urandom % 6);
        23: rnd(1 + $urandom % 16, 90, 50);
        24: rnd(1 + $urandom % 16, 60, 40);
        25: rnd(1 + $urandom % 16, 30, 50);
        26: rnd(1 + $urandom % 16, 15, 50);
        27: rnd(1 + $urandom % 16, 70, 70);
        28: begin gbits(4'b0110, 4, 0); rnd(1 + $urandom % 3, 60, 30); gbits(4'b0110, 4, pg); end
        29: begin i = $urandom % 16; gbits(i[3:0], 4, pg); end
        30: begin gbits(4'b0110, 4, pg); inv(1 + $urandom % 3); gbits(4'b0110, 4, pg); end
        default: begin gbits(3'b011, 3, pg); gbits(3'b011, 3, pg); gbits(4'b0110, 4, pg); end
      endcase
    end
  endtask

  integer ii, jj, kk;
  initial begin
    rst_n = 0; data = 0; data_valid = 0;
    repeat (3) step(0, 0, 0);
    chk_en = 1;
    // ---- directed ----
    inv(3); vbits(4'b0110, 4); inv(3);
    // every placement of one or two invalid cycles (data 0 and data 1) inside / around the sequence
    for (ii = 0; ii < 5; ii = ii + 1)
      for (jj = 0; jj < 4; jj = jj + 1) begin
        for (kk = 0; kk < 4; kk = kk + 1) begin
          if (kk == ii) inv_d(1 + (jj / 2), jj % 2);
          vb(4'b0110 >> (3 - kk));
        end
        if (ii == 4) inv_d(1 + (jj / 2), jj % 2);
        rnd(2, 50, 50);
      end
    // all 16 four-bit values, valid, then with gaps
    for (ii = 0; ii < 16; ii = ii + 1) begin vbits(ii[3:0], 4); inv(1); end
    for (ii = 0; ii < 16; ii = ii + 1) begin gbits(ii[3:0], 4, 60); vbits(4'b1111, 4); end
    // behaviour after the pulse: next cycle valid 0 / valid 1 / invalid 0 / invalid 1
    for (ii = 0; ii < 4; ii = ii + 1) begin
      vbits(4'b0110, 4);
      step(1, ii[0], ii[1]);
      vbits(4'b0110, 4); vbits(4'b0110, 4); inv(2);
      vbits(4'b0110, 4); step(1, ii[0], ii[1]); vbits(3'b110, 3); inv(2);
    end
    vbits(7'b0110110, 7); inv(2); vbits(8'b0110_0110, 8); inv(2); vbits(11'b0110_0110_110, 11); inv(2);
    vbits(10'b01110_01010, 10); vbits(6'b010110, 6); vbits(8'b00110110, 8); inv(2);
    // resets inside / around a sequence
    for (ii = 0; ii <= 4; ii = ii + 1)
      for (jj = 1; jj <= 3; jj = jj + 1) begin
        rnd(2, 50, 50); vbits(4'b0110 >> (4 - ii), ii); rst(jj); vbits(4'b0110, 4 - ii); inv(1); vbits(4'b0110, 4); inv(2);
      end
    for (ii = 0; ii < 4; ii = ii + 1) begin   // reset exactly while the pulse is up / when it would rise
      vbits(4'b0110, 4); for (jj = 0; jj < ii; jj = jj + 1) step(1, $urandom, $urandom); rst(1); vbits(4'b0110, 4); inv(1);
      vbits(3'b011, 3); step(0, 0, 1); rnd(3, 80, 50);
    end
    rst(6); inv(2);
    // ---- every 12-bit window of the valid stream, without and with invalid cycles inside ----
    build_db(10); play_db(10, 0); rst(1);
    build_db(12); play_db(12, 0); rst(1);
    play_db(12, 35); rst(2);
    play_db(10, 75);
    // ---- constrained random ----
    for (kk = 0; kk < 4500; kk = kk + 1) token;
    for (kk = 0; kk < 3000; kk = kk + 1) step(($urandom % 40) != 0, ($urandom % 100) < 45, ($urandom % 100) < 70);
    rnd(20, 50, 50);
    @(posedge clk); #9;
    $finish;
  end

  final begin
    $display("info: ref match cycles = %0d", hits);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule

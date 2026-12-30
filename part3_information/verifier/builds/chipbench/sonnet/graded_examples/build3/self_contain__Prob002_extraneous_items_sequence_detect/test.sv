`timescale 1ns/1ps

// Same behaviour as RefModule but the shift register is cleared to all ones by reset.
// The prompt only says "reset to its initial state"; windows whose result depends on the
// reset value of the shift register are not compared (both models must agree).
module Tb_RefFill1(input clk, input rst_n, input a, output match);
  reg [8:0] a_tem; reg match_f, match_b;
  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin a_tem <= 9'h1FF; match_f <= 1'b0; match_b <= 1'b0; end
    else begin
      a_tem   <= {a_tem[7:0], a};
      match_f <= (a_tem[8:6] == 3'b011);
      match_b <= (a_tem[2:0] == 3'b110);
    end
  end
  assign match = match_f & match_b;
endmodule

module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n;
  reg  a;
  wire match_ref, match_alt, match_dut;

  RefModule    u_ref (.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
  Tb_RefFill1  u_alt (.clk(clk), .rst_n(rst_n), .a(a), .match(match_alt));
  TopModule    u_dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

  integer errors  = 0;
  integer samples = 0;

  task automatic check;
    begin
      samples = samples + 1;
      if ((match_ref === 1'b0 || match_ref === 1'b1) && match_ref === match_alt && match_ref !== match_dut) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b a=%b ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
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
      rst_n = r; a = x;
    end
  endtask

  // asynchronous reset pulse that does not cover any clock edge (low at +2 .. +6)
  task automatic glitch(input x);
    begin
      @(posedge clk); #2;
      a = x; rst_n = 1'b0;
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

  // full 9-bit pattern 011 mmm 110
  function automatic [8:0] pat(input [2:0] m);
    pat = {3'b011, m, 3'b110};
  endfunction

  reg [31:0] seed = 32'h5EED_0002;
  integer k, j, w, run;
  reg [31:0] rnd;
  reg [8:0] t9;

  initial begin
    rst_n = 1'b0; a = 1'b0;
    step(1'b0, 1'b1); step(1'b0, 1'b0); step(1'b0, 1'b1);

    // every middle value, isolated and with different contexts
    for (k = 0; k < 8; k = k + 1) begin
      feed(9'b0, 9);        feed(pat(k), 9); feed(9'b0, 4);
      feed(9'h1FF, 9);      feed(pat(k), 9); feed(9'h1FF, 4);
    end
    // back-to-back and overlapping (1-bit overlap) occurrences
    feed(pat(3'b101), 9); feed(pat(3'b010), 9); feed(pat(3'b111), 9); feed(9'b0, 3);
    feed(pat(3'b000), 9); feed(8'b11_010_110, 8); feed(8'b11_101_110, 8); feed(8'b11_000_110, 8); feed(9'b0, 3);
    // wrong middle length (2 or 4 middle bits) must not match
    for (k = 0; k < 16; k = k + 1) begin
      feed(9'h0AA, 4); feed({3'b011, k[1:0], 3'b110}, 8); feed(9'h055, 4);
      feed(9'h0AA, 4); feed({3'b011, k[3:0], 3'b110}, 10); feed(9'h055, 4);
    end
    // each single-bit flip of the 6 fixed bits, for several middle values
    for (k = 0; k < 9; k = k + 1) begin
      for (j = 0; j < 8; j = j + 3) begin
        feed(9'h1FF, 3); feed(pat(j) ^ (9'd1 << k), 9); feed(9'h000, 3);
        feed(9'h000, 3); feed(pat(j) ^ (9'd1 << k), 9); feed(9'h1FF, 3);
      end
    end
    // front half and back half at the wrong distance (7..11 bits apart)
    for (k = 3; k < 14; k = k + 1) begin
      for (j = 0; j < 4; j = j + 1) begin
        feed(8'h00, 4);
        feed(3'b011, 3);
        feed(j * 5 + 1, k - 6 < 0 ? 0 : k - 6);
        feed(3'b110, 3);
        feed(8'h00, 4);
      end
    end
    // all 512 windows in isolation (reset in front, 9 bits, then 3 idle cycles)
    for (w = 0; w < 512; w = w + 1) begin
      step(1'b0, w[0]);
      feed(w, 9);
      step(1'b1, 1'b0); step(1'b1, 1'b1); step(1'b1, 1'b0);
    end
    // reset in the middle of a pattern at every position: the history must be discarded
    for (k = 1; k < 9; k = k + 1) begin
      for (j = 0; j < 3; j = j + 1) begin
        feed(9'h155, 3);
        feed(pat(j * 3) >> k, 9 - k);              // first 9-k bits of the pattern
        step(1'b0, pat(j * 3) >> (k - 1));          // 1-cycle reset
        feed(pat(j * 3), k);                        // remaining k bits (the tail of the pattern)
        feed(9'h0, 3);
        step(1'b1, 1'b1);
      end
    end
    // same with asynchronous glitch resets (no clock edge inside the reset pulse)
    for (k = 1; k < 9; k = k + 1) begin
      feed(9'h0AA, 3);
      feed(pat(3'b101) >> k, 9 - k);
      glitch(pat(3'b101) >> (k - 1));
      feed(pat(3'b101), k);
      feed(9'h0, 3);
    end
    // reset in every cycle around a detection (2-stage pipeline)
    for (k = 0; k < 6; k = k + 1) begin
      feed(9'h1FF, 2); feed(pat(3'b011), 9);
      for (j = 0; j < k; j = j + 1) step(1'b1, 1'b0);
      step(1'b0, 1'b0); step(1'b1, 1'b0); step(1'b1, 1'b0); feed(9'h0, 3);
      feed(9'h1FF, 2); feed(pat(3'b110), 9);
      for (j = 0; j < k; j = j + 1) step(1'b1, 1'b0);
      glitch(1'b0); step(1'b1, 1'b0); step(1'b1, 1'b0); feed(9'h0, 3);
    end
    // quick reset toggling
    for (k = 0; k < 6; k = k + 1) begin
      step(1'b0, 1'b1); step(1'b1, 1'b0); step(1'b0, 1'b0); step(1'b1, 1'b1); feed(pat(k), 9); feed(9'h0, 2);
    end

    // constrained random: patterns, near misses, resets
    for (k = 0; k < 6000; k = k + 1) begin
      rnd = $random(seed);
      case (rnd[3:0])
        4'd0, 4'd1, 4'd2: feed(pat(rnd[6:4]), 9);
        4'd3:             feed(pat(rnd[6:4]) >> rnd[9:7], 9 - rnd[9:7]);
        4'd4:             feed(pat(rnd[6:4]) ^ (9'd1 << (rnd[10:7] % 9)), 9);
        4'd5:             begin step(1'b0, rnd[7]); if (rnd[8]) step(1'b0, rnd[9]); end
        4'd6:             feed({2'b11, rnd[6:4], 3'b110}, 8);
        4'd7:             if (rnd[4]) glitch(rnd[5]);
        4'd8:             feed(3'b011, 3);
        4'd9:             feed(3'b110, 3);
        default:          begin
                            run = 1 + rnd[7:4] % 7;
                            for (j = 0; j < run; j = j + 1) step(1'b1, $random(seed));
                          end
      endcase
    end
    for (k = 0; k < 4000; k = k + 1) begin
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

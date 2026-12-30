`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n, a;
  wire m_ref, m_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .a(a), .match(m_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .a(a), .match(m_dut));

  // reference X/Z bits are "don't care", everything else must match exactly
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({255'b0, m_ref}, {255'b0, m_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- stimulus helpers
  // "grid point" = 2 ns after a posedge (t = 7, 17, ...). Inputs change on grid points.
  task align;                      // advance to the next grid point (no-op if already on one)
    integer r;
    begin
      r = ($time + 3) % 10;
      if (r != 0) #(10 - r);
    end
  endtask

  task bit1(input b);              // present one bit, advance one clock
    begin a = b; @(posedge clk); #2; end
  endtask

  task bits(input [31:0] v, input integer n);   // v[n-1] first
    integer i;
    begin for (i = n - 1; i >= 0; i = i - 1) bit1(v[i]); end
  endtask

  // asynchronous reset event starting at a grid point: off = 0 (posedge+2) or 5 (posedge+7);
  // dur = 5,10,15,.. ns (dur=5,off=0 is a glitch that contains no rising clock edge)
  task rstev(input integer off, input integer dur);
    begin
      if (off != 0) #(off);
      rst_n = 0; #(dur); rst_n = 1;
      align;
    end
  endtask

  task rstev_rand;
    begin rstev(5 * ($urandom % 2), 5 * (1 + $urandom % 4)); end
  endtask

  task rsthold(input integer n);   // reset held over n rising edges, random data meanwhile
    integer i;
    begin
      rst_n = 0;
      for (i = 0; i < n; i = i + 1) bit1($urandom);
      rst_n = 1;
    end
  endtask

  // ---------------------------------------------------------------- stimulus
  function [8:0] pat(input [2:0] m);
    pat = {3'b011, m, 3'b110};
  endfunction

  function [8:0] fixmask(input integer idx);     // one of the 6 fixed bit positions (8,7,6,2,1,0)
    case (idx % 6)
      0: fixmask = 9'h100;  1: fixmask = 9'h080;  2: fixmask = 9'h040;
      3: fixmask = 9'h004;  4: fixmask = 9'h002;  default: fixmask = 9'h001;
    endcase
  endfunction

  integer n, k, op;
  reg [8:0] l;
  reg [2:0] m1, m2;

  task unit;
    begin
      op = $urandom % 18;
      m1 = $urandom; m2 = $urandom;
      case (op)
        0, 1:    bits($urandom, 1 + $urandom % 12);
        2, 3, 4: bits(pat(m1), 9);
        5:       begin bits(pat(m1), 9); bits({2'b11, m2, 3'b110}, 8); end            // overlap by 1 bit
        6:       begin bits(pat({m1[2:1], 1'b0}), 9); bits({m2[1:0], 3'b110}, 5); end  // overlap by 4 bits
        7:       begin bits(pat(3'b011), 9); bits(3'b110, 3); end                      // overlap by 6 bits
        8:       begin bits(pat(3'b011), 9); bits(3'b110, 3); bits({m2[1:0], 3'b110}, 5); end  // chain 6 then 4
        9:       begin bits(pat(m1), 9); bits(pat(m2), 9); end                         // back to back
        10, 11:  bits(pat(m1) ^ fixmask($urandom % 6), 9);                             // near miss, 1 fixed bit flipped
        12:      begin bits(pat(m1), 9); bit1($urandom); rstev_rand; end               // reset while match is high
        13:      begin bits(pat(m1), 9); rstev_rand; end                               // reset before the flags are registered
        14:      begin                                                                 // reset in the middle of a pattern
                   k = 1 + $urandom % 8;
                   bits(pat(m1) >> (9 - k), k); rstev_rand; bits(pat(m1), 9 - k);
                 end
        15:      rsthold(1 + $urandom % 4);
        16:      begin bits(pat(m1), 9); bit1($urandom); bit1($urandom); bits(pat(m2), 9); bit1(0); rstev_rand; end
        17:      bits(pat(m1) ^ (fixmask($urandom) | fixmask($urandom)), 9);          // up to 2 fixed bits flipped
      endcase
    end
  endtask

  initial begin
    rst_n <= 0; a <= 0;
    @(posedge clk); @(posedge clk); #2;       // reset low over the first two edges (also from t = 0)
    rst_n = 1;
    // directed part: all 8 middle values, isolated
    bits(0, 12);
    for (k = 0; k < 8; k = k + 1) begin bits(pat(k), 9); bits(0, 4); end
    for (k = 0; k < 8; k = k + 1) begin bits(pat(k), 9); bit1(1); bit1(1); bits(0, 3); end
    // every single-bit flip of the fixed bits, every middle value
    for (k = 0; k < 6; k = k + 1) begin
      for (n = 0; n < 8; n = n + 1) begin bits(pat(n) ^ fixmask(k), 9); bits(0, 2); end
    end
    // exhaustive-ish window sweep with a 9-bit LFSR (x^9 + x^5 + 1): every 9-bit window
    l = 9'h1;
    for (n = 0; n < 1100; n = n + 1) begin bit1(l[8]); l = {l[7:0], l[8] ^ l[4]}; end
    bits(0, 12);
    // reset right after the match became visible, with different reset shapes
    for (k = 0; k < 6; k = k + 1) begin
      bits(pat(k), 9); bit1(k[0]);
      rstev(5 * (k % 2), 5 * (1 + k / 2));
      bits(0, 2);
    end
    // reset glitch in the middle of a pattern (no clock edge inside)
    for (k = 1; k < 9; k = k + 1) begin
      bits(pat(3'b101) >> (9 - k), k); rstev(0, 5); bits(pat(3'b101), 9 - k); bits(0, 3);
    end
    // random part
    for (n = 0; n < 6000; n = n + 1) begin
      unit;
      if (($urandom % 30) == 0) rstev_rand;
    end
    bits(0, 3);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

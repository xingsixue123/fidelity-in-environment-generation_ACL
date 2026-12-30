`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n, data;
  wire m_ref, nm_ref, m_dut, nm_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(data), .match(m_ref), .not_match(nm_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .data(data), .match(m_dut), .not_match(nm_dut));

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
      if (!eqx({254'b0, m_ref, nm_ref}, {254'b0, m_dut, nm_dut})) errors = errors + 1;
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
    begin data = b; @(posedge clk); #2; end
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
  localparam [5:0] P = 6'b011100;
  integer n, k, op, p;
  reg [5:0] g;

  // a random 6-bit group of one of several kinds
  task pick_group;
    begin
      op = $urandom % 10;
      case (op)
        0, 1, 2, 3: g = P;                                     // matching group
        4, 5:       g = P ^ (6'd1 << ($urandom % 6));          // diverges at exactly one position
        6:          begin                                      // matches a prefix of length k, then diverges, then random
                      k = $urandom % 6;
                      g = $urandom;
                      g = (P & ~(6'b111111 >> k)) | (~P & (6'b100000 >> k)) | (g & (6'b011111 >> k));
                    end
        7:          g = {P[5:1], ~P[0]};                       // only the last bit differs
        default:    g = $urandom;
      endcase
    end
  endtask

  task grp;                       // one clean group
    begin pick_group; bits(g, 6); end
  endtask

  task unit;
    begin
      op = $urandom % 16;
      case (op)
        0, 1, 2, 3, 4, 5: grp;
        6:  begin grp; grp; grp; end
        7:  begin                                              // pattern straddling a group boundary
              k = 1 + $urandom % 5;
              bits($urandom, k); bits(P, 6); bits($urandom, 6 - k);
            end
        8:  begin grp; rstev_rand; end                         // reset while the pulse is visible
        9:  begin                                              // reset in the middle of a group, group abandoned
              pick_group; p = $urandom % 7;
              bits(g >> (6 - p), p); rstev_rand;
            end
        10: begin                                              // reset in the middle of a group, rest of bits continue
              pick_group; p = 1 + $urandom % 5;
              bits(g >> (6 - p), p); rstev_rand; bits(g, 6 - p); bits($urandom, p);
            end
        11: begin bits(P, 6); bit1($urandom); rstev_rand; bits(P, 6); end    // reset one bit into the next group
        12: rsthold(1 + $urandom % 3);
        13: begin grp; rsthold(1 + $urandom % 3); grp; end
        14: begin bits(P, 3); rstev(0, 5); bits(P, 6); end     // glitch after 3 bits, then a full matching group
        15: begin bits(P[2:0], 3); rstev(5, 5); bits(P, 6); end
      endcase
    end
  endtask

  initial begin
    rst_n <= 0; data <= 0;
    @(posedge clk); @(posedge clk); #2;       // reset low over the first two edges (also from t = 0)
    rst_n = 1;
    // directed part
    bits(P, 6); bits(P, 6); bits(P, 6);
    bits(0, 6); bits(6'b111111, 6); bits(P, 6);
    for (k = 0; k < 6; k = k + 1) begin bits(P ^ (6'b100000 >> k), 6); bits(P, 6); end
    for (k = 0; k < 64; k = k + 1) bits(k, 6);                 // every 6-bit group once, back to back
    for (k = 1; k < 6; k = k + 1) begin bits(0, k); bits(P, 6); bits(0, 6 - k); bits(P, 6); end
    for (k = 0; k < 7; k = k + 1) begin   // reset glitch after k bits of a matching group, then 6 fresh bits
      bits(P >> (6 - k), k); rstev(0, 5); bits(P, 6); bits(P, 6);
    end
    for (k = 0; k < 6; k = k + 1) begin   // reset while the pulse is visible, various shapes
      bits(P, 6); rstev(5 * (k % 2), 5 * (1 + k / 2)); bits(P, 6);
      bits(P ^ 6'b000010, 6); rstev(5 * (k % 2), 5 * (1 + k / 2)); bits(P, 6);
    end
    // random part
    for (n = 0; n < 5000; n = n + 1) begin
      unit;
      if (($urandom % 30) == 0) rstev_rand;
    end
    bits(0, 7);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

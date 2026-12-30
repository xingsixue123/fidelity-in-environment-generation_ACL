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
  localparam [7:0] P = 8'b0111_0001;
  integer n, k, op;

  task unit;
    begin
      op = $urandom % 14;
      case (op)
        0, 1, 2: bits($urandom, 1 + $urandom % 10);
        3, 4:    bits(P, 8);
        5:       begin bits(P, 8); bits(6'b110001, 6); end                  // overlapping occurrences
        6:       bits(P ^ (8'd1 << ($urandom % 8)), 8);                     // near miss (1 bit flipped)
        7:       begin bits(P, 8); bits(P, 8); end                          // back to back
        8:       begin bits(P, 8); bit1($urandom); rstev_rand; end          // reset while match is high
        9:       begin                                                      // reset in the middle of a pattern
                   k = 1 + $urandom % 7;
                   bits(P >> (8 - k), k); rstev_rand; bits(P, 8 - k);
                 end
        10:      begin bits(P, 8); rstev_rand; end                          // reset before match is registered
        11:      rsthold(1 + $urandom % 4);
        12:      begin bits(P, 8); bit1($urandom); bit1($urandom); bits(P, 8); bit1(0); rstev_rand; end
        13:      bits(P ^ ((8'd1 << ($urandom % 8)) | (8'd1 << ($urandom % 8))), 8);  // up to 2 flips
      endcase
    end
  endtask

  initial begin
    rst_n <= 0; a <= 0;
    @(posedge clk); @(posedge clk); #2;       // reset low over the first two edges (also from t = 0)
    rst_n = 1;
    // directed part
    bits(0, 12);
    bits(P, 8);  bits(0, 4);
    bits(P, 8);  bits(6'b110001, 6); bits(0, 3);
    for (k = 0; k < 8; k = k + 1) begin bits(P ^ (8'd1 << k), 8); bits(0, 2); end
    for (k = 1; k < 8; k = k + 1) begin     // pattern interrupted by a reset glitch (no clock edge inside)
      bits(P >> (8 - k), k); rstev(0, 5); bits(P, 8 - k); bits(0, 3);
    end
    for (k = 0; k < 6; k = k + 1) begin     // reset right after the match became visible
      bits(P, 8); bit1(k[0]);
      rstev(5 * (k % 2), 5 * (1 + k / 2));
      bits(0, 2);
    end
    // random part
    for (n = 0; n < 5000; n = n + 1) begin
      unit;
      if (($urandom % 25) == 0) rstev_rand;
    end
    bits(0, 3);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

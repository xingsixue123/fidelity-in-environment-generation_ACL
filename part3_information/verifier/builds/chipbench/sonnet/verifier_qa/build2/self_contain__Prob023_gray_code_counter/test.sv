`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n;
  wire [3:0] g_ref, g_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .gray_out(g_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .gray_out(g_dut));

  // reference X (and only reference X) is "don't care" per bit
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({252'b0, g_ref}, {252'b0, g_dut})) errors = errors + 1;
      #5;
    end
  end

  // wait n rising edges, land 2 ns after the last one
  task automatic edges(input integer n);
    begin
      repeat (n) @(posedge clk);
      #2;
    end
  endtask

  // Called at posedge+2.  Assert reset a ns after the latest posedge, hold it w ns,
  // release, then resynchronise to posedge+2 of the first edge after the release.
  task automatic rst_ev(input real a, input real w);
    begin
      #(a - 2.0);
      rst_n = 1'b0;
      #(w);
      rst_n = 1'b1;
      @(posedge clk);
      #2;
    end
  endtask

  integer i, L, k;
  real ra, rw;
  initial begin
    rst_n <= 1'b0;                          // asynchronous reset from t = 0
    @(posedge clk); #2;
    edges(2);                               // reset low over 3 rising edges
    rst_n = 1'b1;
    edges(200);                             // > 6 full 16-state cycles (32 edges per cycle)

    // directed resets; rst_ev(a, w): low from posedge+a to posedge+a+w (deassert never on an edge or sample instant)
    // (after rst_ev we are 1 edge after release, so edges(n) leaves n+1 post-release edges: phase = (n+1) mod 2)
    rst_ev(2.0, 12.5);                      // low across exactly 1 posedge
    edges(64);                              // 65 edges after release (two full cycles + 1): odd phase
    rst_ev(2.0, 12.5);                      // reset at odd phase (next edge would advance)
    edges(7);                               // even phase
    rst_ev(2.0, 12.5);                      // reset at even phase
    edges(3);
    rst_ev(2.0, 22.5);                      // low across 2 posedges
    edges(5);
    rst_ev(6.0, 2.5);                       // asserted after the negedge, no clock edge inside
    edges(1);
    rst_ev(2.0, 1.0);                       // short glitch between edges, no clock edge inside
    edges(2);
    rst_ev(2.0, 1.0);                       // glitch at the odd phase
    edges(40);
    rst_ev(3.0, 31.5);                      // low across 3 posedges
    edges(33);

    // random sequence of runs and resets (both parities, both assert phases)
    for (i = 0; i < 80; i = i + 1) begin
      L = $urandom_range(1, 40);
      edges(L);
      k = $urandom_range(0, 5);
      case (k)
        0: begin ra = 2.0; rw = 1.0;  end
        1: begin ra = 2.0; rw = 12.5; end
        2: begin ra = 3.0; rw = 21.5; end
        3: begin ra = 6.0; rw = 2.5;  end
        4: begin ra = 7.5; rw = 11.0; end
        default: begin ra = 2.0; rw = 26.5; end
      endcase
      rst_ev(ra, rw);
    end
    edges(100);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

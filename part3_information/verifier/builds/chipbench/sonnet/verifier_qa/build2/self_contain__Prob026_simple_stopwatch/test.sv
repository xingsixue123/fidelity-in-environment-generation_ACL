`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n;
  wire [5:0] sec_ref, min_ref, sec_dut, min_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .second(sec_ref), .minute(min_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .second(sec_dut), .minute(min_dut));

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
      if (!eqx({244'b0, min_ref, sec_ref}, {244'b0, min_dut, sec_dut})) errors = errors + 1;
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

  // Called at posedge+2.  Assert reset a ns after the latest posedge, hold it w ns, release,
  // then resynchronise to posedge+2 of the first edge after the release (a+w must not hit an edge / sample instant).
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
    edges(3800);                            // runs to the pause (reached after 3601 edges) and ~200 edges beyond
    // reset after the pause, two complete minutes, reset exactly after second reached 60
    rst_ev(2.0, 12.5);
    edges(60 + 60 + 1);
    rst_ev(2.0, 12.5);
    edges(58);                              // 59 edges after release: second = 59
    rst_ev(7.5, 11.0);
    edges(59);                              // 60 edges after release: second = 60
    rst_ev(2.0, 22.5);
    edges(60);                              // 61 edges after release: second went 60 -> 1, minute = 1
    rst_ev(3.0, 0.8);                       // glitch between edges, no clock edge inside
    edges(300);
    rst_ev(6.0, 2.5);
    edges(1);
    rst_ev(2.0, 1.0);
    edges(61);
    // random short runs with resets of various kinds
    for (i = 0; i < 60; i = i + 1) begin
      L = $urandom_range(1, 400);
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
    // final: another complete run to the pause and beyond, then reset in the paused state
    rst_ev(2.0, 12.5);
    edges(3601 + 150);
    rst_ev(4.5, 14.0);
    edges(70);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg rst_n, set;
  reg [3:0] set_num;
  wire zero_ref, zero_dut;
  wire [3:0] num_ref, num_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(num_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(num_dut));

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
      if (!eqx({251'b0, zero_ref, num_ref}, {251'b0, zero_dut, num_dut})) errors = errors + 1;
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

  function automatic [3:0] rnd_num(input integer dummy);
    integer r;
    begin
      r = $urandom_range(0, 7);
      if (r == 0)      rnd_num = 4'd0;
      else if (r == 1) rnd_num = 4'hF;
      else             rnd_num = $urandom;
    end
  endfunction

  integer i, ph, k, pset;
  real ra, rw;
  initial begin
    rst_n <= 1'b0;  set <= 1'b0;  set_num <= 4'd0;     // asynchronous reset from t = 0
    @(posedge clk); #2;
    edges(2);                               // reset low over 3 rising edges
    rst_n = 1'b1;
    edges(40);                              // free counting through two wraps F -> 0

    // directed: set to every value, one cycle each, then free running
    for (i = 0; i < 16; i = i + 1) begin
      set = 1'b1; set_num = i[3:0];
      edges(1);
      set = 1'b0;
      edges(3);
    end
    // consecutive set cycles with changing set_num (incl. 0 and F), held set
    set = 1'b1;
    for (i = 0; i < 20; i = i + 1) begin set_num = rnd_num(0); edges(1); end
    set = 1'b0; edges(20);
    // set to F then wrap, set to 0 repeatedly
    set = 1'b1; set_num = 4'hF; edges(1); set = 1'b0; edges(4);
    set = 1'b1; set_num = 4'h0; edges(1); set = 1'b0; edges(4);
    set = 1'b1; set_num = 4'h0; edges(3); set = 1'b0; edges(4);
    // set in the first cycles after a reset release
    rst_ev(2.0, 12.5);                      // one edge after release; set low
    edges(5);
    set = 1'b1; set_num = 4'd7;
    rst_ev(2.0, 12.5);                      // set already high at the first edge after release
    set = 1'b0; edges(6);
    set = 1'b1; set_num = 4'd0; rst_ev(7.5, 11.0); edges(2); set = 1'b0; edges(4);
    set = 1'b1; set_num = 4'hF; rst_ev(2.0, 22.5); set = 1'b0; edges(1); set = 1'b1; set_num = 4'd5; edges(1); set = 1'b0; edges(10);
    rst_ev(3.0, 0.8);                       // glitch between edges, no clock edge inside
    edges(8);
    rst_ev(6.0, 2.5);
    edges(8);
    set = 1'b0;

    // random traffic with three different set densities and random resets
    for (ph = 0; ph < 3; ph = ph + 1) begin
      pset = (ph == 0) ? 2 : (ph == 1) ? 4 : 16;           // set probability 1/2, 1/4, 1/16
      for (i = 0; i < 1500; i = i + 1) begin
        set     = ($urandom_range(0, pset - 1) == 0);
        set_num = rnd_num(0);
        if ($urandom_range(0, 59) == 0) begin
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
        end else
          edges(1);
      end
    end
    edges(5);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

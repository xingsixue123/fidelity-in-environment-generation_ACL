`timescale 1ns/1ps

// Stimulus generator for one FIFO instance (own xorshift random source, inputs change 2 ns after a posedge,
// reset events happen between clock edges).
module tb_gen #(parameter DEPTH = 16, parameter [31:0] SEED = 32'h1)(
  input            clk,
  output reg       rst_n,
  output reg       winc,
  output reg       rinc,
  output reg [7:0] wdata,
  output reg       done
);
  reg [31:0] s;
  reg [7:0]  pw, pr;
  reg        quiet;

  function [31:0] xs(input [31:0] x);
    reg [31:0] y;
    begin
      y = x ^ (x << 13);
      y = y ^ (y >> 17);
      y = y ^ (y << 5);
      xs = y;
    end
  endfunction

  // one clock cycle: drive winc/rinc/wdata 2 ns after the posedge
  task step(input w, input r);
    begin
      @(posedge clk); #2;
      s = xs(s);
      winc = w; rinc = r; wdata = s[23:16];
    end
  endtask

  task steps(input integer n, input w, input r);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) step(w, r);
    end
  endtask

  // random traffic with the given write / read densities (percent)
  task rnd(input integer n, input integer a, input integer b);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        @(posedge clk); #2;
        s = xs(s); winc  = ((s[31:16] % 100) < a);
        s = xs(s); rinc  = ((s[31:16] % 100) < b);
        s = xs(s); wdata = s[23:16];
      end
    end
  endtask

  // asynchronous reset asserted 2 ns after a posedge, released after n further posedges
  // (traffic stays random while reset is active)
  task rst_hold(input integer n, input integer a, input integer b);
    integer i;
    begin
      @(posedge clk); #2;
      rst_n = 1'b0;
      s = xs(s); winc = ((s[31:16] % 100) < a);
      s = xs(s); rinc = ((s[31:16] % 100) < b);
      s = xs(s); wdata = s[23:16];
      for (i = 0; i < n; i = i + 1) begin
        @(posedge clk); #2;
        s = xs(s); winc  = ((s[31:16] % 100) < a);
        s = xs(s); rinc  = ((s[31:16] % 100) < b);
        s = xs(s); wdata = s[23:16];
      end
      rst_n = 1'b1;
    end
  endtask

  // reset pulse that does not span any clock edge (assert 2 ns after posedge, release 2 ns later)
  task rst_pulse;
    begin
      @(posedge clk); #2;
      rst_n = 1'b0;
      #2;
      rst_n = 1'b1;
    end
  endtask

  // reset asserted 2 ns after a negedge (i.e. 7 ns after the posedge), released 2 ns later
  task rst_pulse_neg;
    begin
      @(negedge clk); #2;
      rst_n = 1'b0;
      #2;
      rst_n = 1'b1;
    end
  endtask

  integer k, m;
  initial begin
    s = SEED;
    done = 1'b0;
    rst_n <= 1'b0; winc <= 1'b0; rinc <= 1'b0; wdata <= 8'h00;

    // ---------------- initial reset (3 posedges)
    @(posedge clk); @(posedge clk); @(posedge clk); #2;
    rst_n = 1'b1;
    steps(2, 0, 0);

    // ---------------- read while empty (ignored), then single write / read
    steps(3, 0, 1);
    step(1, 1);          // simultaneous r/w when empty: only the write is taken
    step(0, 0);
    step(0, 1);          // read it back (rdata changes)
    steps(2, 0, 0);
    steps(2, 0, 1);      // read while empty again (rdata holds)
    step(1, 1);          // write + read when empty: read ignored, rdata holds
    step(1, 1);          // now 1 entry: both accepted
    step(0, 1);
    steps(2, 0, 0);

    // ---------------- fill past full, drain past empty
    steps(DEPTH + 6, 1, 0);
    steps(2, 0, 0);
    steps(DEPTH + 6, 0, 1);
    steps(2, 0, 0);

    // ---------------- boundaries: DEPTH-1 entries, 1 more, extra writes, single reads
    steps(DEPTH - 1, 1, 0); steps(2, 0, 0);
    step(1, 0);                       // becomes full
    steps(2, 0, 0);
    steps(3, 1, 0);                   // writes while full (ignored)
    step(0, 1);                       // one read frees an entry
    step(1, 0);                       // write refills (full again)
    step(1, 0);                       // ignored
    step(1, 1);                       // full: write ignored, read accepted
    step(1, 1);                       // now not full: both accepted
    step(1, 1);
    steps(3, 0, 0);
    steps(DEPTH + 2, 0, 1);           // drain past empty
    step(1, 1);                       // empty: only write
    step(1, 1);                       // both
    steps(DEPTH, 0, 1);

    // ---------------- sustained simultaneous r/w from full and from empty
    steps(DEPTH + 2, 1, 0);
    steps(8, 1, 1);                   // starts full
    steps(DEPTH + 4, 0, 1);
    steps(8, 1, 1);                   // starts empty
    steps(DEPTH + 4, 0, 1);

    // ---------------- random traffic with varying densities
    rnd(250, 50, 50);
    rnd(250, 80, 40);
    rnd(250, 40, 80);
    rnd(200, 100, 100);
    rnd(250, 100, 50);
    rnd(250, 50, 100);
    rnd(250, 20, 20);
    rnd(250, 90, 90);
    rnd(250, 60, 55);
    rnd(250, 55, 60);

    // ---------------- mid-run asynchronous resets (between clock edges); rdata keeps its value
    for (m = 0; m < 9; m = m + 1) begin
      case (m % 3)
        0: rnd(40 + 3*m, 80, 20);     // tends towards full
        1: rnd(30 + 2*m, 20, 80);     // tends towards empty
        2: rnd(50 + 5*m, 60, 50);
      endcase
      case (m % 4)
        0: rst_hold(1 + (m % 3), 70, 70);
        1: rst_pulse;
        2: rst_pulse_neg;
        3: rst_hold(1, 50, 50);
      endcase
      // after reset: the FIFO must be empty and fully usable again
      rnd(8, 0, 100);
      rnd(DEPTH + 6, 100, 0);
      rnd(DEPTH + 6, 50, 100);
      rnd(60, 70, 60);
    end
    // reset while exactly full
    steps(DEPTH + 3, 1, 0);
    rst_hold(2, 0, 0);
    steps(3, 0, 1);
    rnd(200, 60, 60);

    steps(4, 0, 0);
    done = 1'b1;
  end
endmodule

module tb;
  reg clk = 1'b0;
  initial forever #5 clk = ~clk;

  // instance 0: default parameters (WIDTH=8, DEPTH=16)  -- no overrides
  wire       rst0, wi0, ri0; wire [7:0] wd0; wire done0;
  wire       wf0_r, re0_r, wf0_d, re0_d; wire [7:0] rd0_r, rd0_d;
  tb_gen #(.DEPTH(16), .SEED(32'h1234ABCD)) g0 (.clk(clk), .rst_n(rst0), .winc(wi0), .rinc(ri0), .wdata(wd0), .done(done0));
  RefModule ref0 (.clk(clk), .rst_n(rst0), .winc(wi0), .rinc(ri0), .wdata(wd0), .wfull(wf0_r), .rempty(re0_r), .rdata(rd0_r));
  TopModule dut0 (.clk(clk), .rst_n(rst0), .winc(wi0), .rinc(ri0), .wdata(wd0), .wfull(wf0_d), .rempty(re0_d), .rdata(rd0_d));

  // instance 1: WIDTH=8, DEPTH=4
  wire       rst1, wi1, ri1; wire [7:0] wd1; wire done1;
  wire       wf1_r, re1_r, wf1_d, re1_d; wire [7:0] rd1_r, rd1_d;
  tb_gen #(.DEPTH(4), .SEED(32'h0BADF00D)) g1 (.clk(clk), .rst_n(rst1), .winc(wi1), .rinc(ri1), .wdata(wd1), .done(done1));
  RefModule #(.WIDTH(8), .DEPTH(4)) ref1 (.clk(clk), .rst_n(rst1), .winc(wi1), .rinc(ri1), .wdata(wd1), .wfull(wf1_r), .rempty(re1_r), .rdata(rd1_r));
  TopModule #(.WIDTH(8), .DEPTH(4)) dut1 (.clk(clk), .rst_n(rst1), .winc(wi1), .rinc(ri1), .wdata(wd1), .wfull(wf1_d), .rempty(re1_d), .rdata(rd1_d));

  // instance 2: WIDTH=8, DEPTH=32
  wire       rst2, wi2, ri2; wire [7:0] wd2; wire done2;
  wire       wf2_r, re2_r, wf2_d, re2_d; wire [7:0] rd2_r, rd2_d;
  tb_gen #(.DEPTH(32), .SEED(32'h5EED1234)) g2 (.clk(clk), .rst_n(rst2), .winc(wi2), .rinc(ri2), .wdata(wd2), .done(done2));
  RefModule #(.WIDTH(8), .DEPTH(32)) ref2 (.clk(clk), .rst_n(rst2), .winc(wi2), .rinc(ri2), .wdata(wd2), .wfull(wf2_r), .rempty(re2_r), .rdata(rd2_r));
  TopModule #(.WIDTH(8), .DEPTH(32)) dut2 (.clk(clk), .rst_n(rst2), .winc(wi2), .rinc(ri2), .wdata(wd2), .wfull(wf2_d), .rempty(re2_d), .rdata(rd2_d));

  // reference X is "don't care" per bit (wildcard equality); X/Z in the DUT where the reference is 0/1 mismatches
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({247'b0, wf0_r, re0_r, rd0_r}, {247'b0, wf0_d, re0_d, rd0_d}) ||
          !eqx({247'b0, wf1_r, re1_r, rd1_r}, {247'b0, wf1_d, re1_d, rd1_d}) ||
          !eqx({247'b0, wf2_r, re2_r, rd2_r}, {247'b0, wf2_d, re2_d, rd2_d}))
        errors = errors + 1;
      #5;
    end
  end

  initial begin
    wait (done0 && done1 && done2);
    @(posedge clk); #2;
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

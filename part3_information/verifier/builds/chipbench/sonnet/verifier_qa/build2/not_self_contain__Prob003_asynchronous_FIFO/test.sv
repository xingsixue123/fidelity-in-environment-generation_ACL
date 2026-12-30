`timescale 1ns/1ps

// Asynchronous FIFO testbench.
//  wclk / rclk have independent, non-integer-related periods that change between blocks (writer faster,
//  reader faster, much faster, equal period).  All write-domain edges lie on a 0.5 ns grid, all read-domain
//  edges on the same grid shifted by 0.3 ns, so the two clocks never have simultaneous edges.
//  The outputs are sampled 0.1 ns before EVERY edge (rising and falling) of BOTH clocks, so every interval
//  between two consecutive clock edges is observed.  Stimulus of a domain changes 2 ns after a posedge of
//  its own clock; reset events happen between clock edges; both resets are always applied together while
//  the traffic is quiet, so the two pointers re-synchronise.
module tb;
  reg wclk = 1'b0, rclk = 1'b0;
  real wper = 10.0, rper = 13.0;

  reg       wrstn, rrstn, winc, rinc;
  reg [7:0] wdata;

  wire       wfull_r, rempty_r, wfull_d, rempty_d;
  wire [7:0] rdata_r, rdata_d;

  RefModule ref_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                   .wdata(wdata), .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
  TopModule dut_i (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc),
                   .wdata(wdata), .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

  // reference X is "don't care" per bit (wildcard equality); X/Z in the DUT where the reference is 0/1 mismatches
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  task do_sample;
    begin
      samples = samples + 1;
      if (!eqx({246'b0, wfull_r, rempty_r, rdata_r}, {246'b0, wfull_d, rempty_d, rdata_d}))
        errors = errors + 1;
    end
  endtask

  // clocks: first wclk posedge at 5.0 ns, first rclk posedge at 3.3 ns; a sample is taken 0.1 ns before each edge
  initial begin
    #4.9; do_sample; #0.1; wclk = 1'b1;
    forever begin
      #(wper/2.0 - 0.1); do_sample; #0.1; wclk = 1'b0;
      #(wper/2.0 - 0.1); do_sample; #0.1; wclk = 1'b1;
    end
  end
  initial begin
    #3.2; do_sample; #0.1; rclk = 1'b1;
    forever begin
      #(rper/2.0 - 0.1); do_sample; #0.1; rclk = 1'b0;
      #(rper/2.0 - 0.1); do_sample; #0.1; rclk = 1'b1;
    end
  end

  real t_rpos = 0.0;
  always @(posedge rclk) t_rpos = $realtime;

  // ------------------------------------------------------------------ stimulus
  function [31:0] xs(input [31:0] x);
    reg [31:0] y;
    begin
      y = x ^ (x << 13);
      y = y ^ (y >> 17);
      y = y ^ (y << 5);
      xs = y;
    end
  endfunction

  reg [31:0] sw = 32'h2545F491, sr = 32'h6C078965, sm = 32'h9E3779B1;
  reg [7:0]  pw = 8'd0, pr = 8'd0;      // write / read densities (percent)
  reg        qw = 1'b1, qr = 1'b1;      // quiet: no random requests
  integer    wcnt = 0, rcnt = 0;        // directed bursts (consecutive requests)

  always @(posedge wclk) begin
    #2;
    sw = xs(sw);
    winc = (wcnt > 0) ? 1'b1 : (!qw && ((sw[31:16] % 100) < pw));
    if (wcnt > 0) wcnt = wcnt - 1;
    sw = xs(sw);
    wdata = sw[23:16];
  end
  always @(posedge rclk) begin
    #2;
    sr = xs(sr);
    rinc = (rcnt > 0) ? 1'b1 : (!qr && ((sr[31:16] % 100) < pr));
    if (rcnt > 0) rcnt = rcnt - 1;
  end

  function real maxper(input real a, input real b);
    maxper = (a > b) ? a : b;
  endfunction

  // let everything in flight (pointer registers + synchronisers) settle
  task settle;
    begin
      #(10.0 * maxper(wper, rper));
    end
  endtask

  task wb(input integer n);     // write burst: winc high for n consecutive wclk cycles
    begin
      wcnt = n;
      repeat (n + 1) @(posedge wclk);
    end
  endtask
  task rb(input integer n);     // read burst: rinc high for n consecutive rclk cycles
    begin
      rcnt = n;
      repeat (n + 1) @(posedge rclk);
    end
  endtask

  // both resets asserted at the same instant between clock edges while traffic is quiet; released
  // later, each 2 ns after a posedge of its own clock (order selectable)
  task full_reset(input integer hold_cycles, input integer r_first);
    begin
      qw = 1'b1; qr = 1'b1;
      settle;
      @(posedge wclk); #2;
      wrstn = 1'b0; rrstn = 1'b0;
      #(hold_cycles * maxper(wper, rper));
      if (r_first) begin
        @(posedge rclk); #2; rrstn = 1'b1;
        @(posedge wclk); #2; wrstn = 1'b1;
      end else begin
        @(posedge wclk); #2; wrstn = 1'b1;
        @(posedge rclk); #2; rrstn = 1'b1;
      end
      settle;
      qw = 1'b0; qr = 1'b0;
    end
  endtask

  // short simultaneous reset pulse (1.5 ns) that contains no rising clock edge of either clock
  task pulse_reset;
    begin
      qw = 1'b1; qr = 1'b1;
      settle;
      @(posedge wclk); #2;
      while ((t_rpos + rper - $realtime) < 2.5) begin
        @(posedge wclk); #2;
      end
      wrstn = 1'b0; rrstn = 1'b0;
      #1.5;
      wrstn = 1'b1; rrstn = 1'b1;
      settle;
      qw = 1'b0; qr = 1'b0;
    end
  endtask

  // one block of tests for a given pair of clock periods
  task blk(input real wp, input real rp, input integer nrand);
    integer i, d;
    reg [7:0] a, b;
    begin
      wper = wp; rper = rp;
      pw = 0; pr = 0; qw = 1'b0; qr = 1'b0; wcnt = 0; rcnt = 0;
      settle;

      // fill past full, then drain past empty
      pw = 100; pr = 0;   repeat (34) @(posedge wclk);
      pw = 0;   pr = 100; repeat (34) @(posedge rclk);
      pw = 0;   pr = 0;   settle;

      // directed boundary sequences
      wb(15); settle;                  // one entry short of full
      wb(1);  settle;                  // full
      wb(3);  settle;                  // writes while full (ignored)
      rb(1);                           // free one entry
      wb(5);  settle;                  // refill; first attempts race with the delayed flag deassertion
      rb(20); settle;                  // drain past empty
      wb(1);  settle;                  // single entry
      rb(3);  settle;
      fork wb(1); rb(8); join          // read attempts racing with the delayed deassertion of rempty
      settle;
      fork wb(6); rb(2); join
      settle;
      rb(8);  settle;
      fork wb(20); rb(20); join        // simultaneous bursts from empty
      settle;
      rb(20); settle;
      wb(20); settle;
      fork wb(20); rb(20); join        // simultaneous bursts from full
      settle;
      rb(20); settle;

      // sustained simultaneous traffic (steady flapping at full, then at empty)
      pw = 100; pr = 0;   repeat (30) @(posedge wclk);
      pw = 100; pr = 100; repeat (60) @(posedge wclk);
      pw = 0;   pr = 100; repeat (34) @(posedge rclk);
      pw = 100; pr = 100; repeat (60) @(posedge wclk);
      pw = 0;   pr = 100; repeat (4) @(posedge rclk);
      pw = 100; pr = 0;   repeat (8) @(posedge wclk);
      pw = 0;   pr = 0;   settle;

      // random traffic with varying densities
      for (i = 0; i < nrand; i = i + 1) begin
        sm = xs(sm); a = (sm[19:16] % 8);
        sm = xs(sm); b = (sm[19:16] % 8);
        case (a) 0: pw = 0; 1: pw = 10; 2: pw = 30; 3: pw = 50; 4: pw = 70; 5: pw = 90; 6: pw = 100; default: pw = 60; endcase
        case (b) 0: pr = 0; 1: pr = 10; 2: pr = 30; 3: pr = 50; 4: pr = 70; 5: pr = 90; 6: pr = 100; default: pr = 55; endcase
        sm = xs(sm); d = 6 + (sm[23:16] % 40);
        repeat (d) @(posedge wclk);
      end
      pw = 0; pr = 0; settle;

      // resets: with entries stored, when full, after a pulse; the FIFO must work afterwards
      pw = 100; pr = 0; repeat (9) @(posedge wclk); pw = 0; pr = 0;
      full_reset(2, 0);
      pw = 70; pr = 30; repeat (20) @(posedge wclk);
      pw = 40; pr = 100; repeat (30) @(posedge rclk);

      pw = 100; pr = 0; repeat (30) @(posedge wclk); pw = 0; pr = 0;
      full_reset(3, 1);
      pw = 100; pr = 0; repeat (6) @(posedge wclk);
      pw = 60; pr = 60; repeat (30) @(posedge wclk);

      pw = 100; pr = 0; repeat (7) @(posedge wclk); pw = 0; pr = 0;
      pulse_reset;
      pw = 100; pr = 0; repeat (20) @(posedge wclk);
      pw = 50; pr = 50; repeat (20) @(posedge wclk);

      pw = 100; pr = 0; repeat (30) @(posedge wclk); pw = 0; pr = 0;
      pulse_reset;
      pw = 30; pr = 80; repeat (10) @(posedge rclk);
      pw = 80; pr = 80; repeat (40) @(posedge wclk);
      pw = 0; pr = 0; settle;
    end
  endtask

  initial begin
    wrstn <= 1'b0; rrstn <= 1'b0; winc <= 1'b0; rinc <= 1'b0; wdata <= 8'h00;

    // initial reset of both domains, released 2 ns after a posedge of the own clock
    repeat (3) @(posedge wclk); #2;
    wrstn = 1'b1;
    repeat (3) @(posedge rclk); #2;
    rrstn = 1'b1;
    settle;

    blk(10.0, 13.0, 40);
    blk(13.0, 10.0, 40);
    blk(16.0,  7.0, 40);
    blk( 7.0, 16.0, 40);
    blk(11.0,  9.0, 30);
    blk( 9.0, 11.0, 30);
    blk(12.0, 12.0, 30);
    blk(10.0, 10.0, 20);
    blk(10.0, 14.0, 30);
    blk(14.0, 10.0, 30);

    settle;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

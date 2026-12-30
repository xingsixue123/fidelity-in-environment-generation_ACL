`timescale 1ns/1ps
// Testbench: serial-to-parallel converter (6 bits per word, ready_a rises one edge after reset release), async active-low reset.
module tb;
  localparam W = 1;

  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg           rst_n    = 1'b1;
  reg           valid_a = 1'b0;
  reg  [W-1:0]  data_a  = {W{1'b0}};

  wire         ra_r, ra_d, vb_r, vb_d;
  wire [5:0]   db_r, db_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                  .ready_a(ra_r), .valid_b(vb_r), .data_b(db_r));
  TopModule dut0 (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                  .ready_a(ra_d), .valid_b(vb_d), .data_b(db_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({ra_r, vb_r, db_r} !== {ra_d, vb_d, db_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst_n=%b va=%b da=%b : ref ra=%b vb=%b db=%b dut ra=%b vb=%b db=%b",
                     $time, ph, rst_n, valid_a, data_a, ra_r, vb_r, db_r, ra_d, vb_d, db_d);
        end
      end
    end
  endtask

  // four compare points per clock period: just after the edge, before and after the
  // falling edge, and just before the next rising edge.
  always @(posedge clk) begin
    #0.5 check(0);
    #3.5 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ---------------------------------------------------------------- stimulus helpers
  // Inputs presented in a step are changed at posedge+1 and are sampled by the next posedge.
  task automatic step(input v, input [W-1:0] d);
    begin @(posedge clk); #1; valid_a = v; data_a = d; end
  endtask
  task automatic idle(input integer n);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        @(posedge clk); #1; valid_a = 1'b0; data_a = $urandom;   // garbage while invalid
      end
    end
  endtask

  // asynchronous reset pulse generator: pulse starts rst_ta ns after the edge at which it was requested
  real  rst_ta, rst_len;
  event rst_go;
  always @(rst_go) begin : rst_thread
    real a, l;
    a = rst_ta; l = rst_len;
    #(a);
    rst_n = 1'b0;
    #(l);
    rst_n = 1'b1;
  end
  // like step(), but also requests an async reset pulse (relative to the sampling edge of the previous step)
  task automatic stepR(input v, input [W-1:0] d, input real ta, input real len);
    begin
      @(posedge clk);
      rst_ta = ta; rst_len = len; -> rst_go;
      #1; valid_a = v; data_a = d;
    end
  endtask

  // ---------------------------------------------------------------- random reset thread
  reg     auto_en = 1'b0;
  integer auto_mean = 40;
  integer rcyc, k;
  real    ta, tl;
  initial begin
    forever begin
      @(posedge clk);
      if (auto_en) begin
        rcyc = 1 + ($urandom % (2 * auto_mean));
        repeat (rcyc) @(posedge clk);
        if (auto_en) begin
          k  = $urandom % 18;
          ta = 1.25 + 0.5 * k;                   // 1.25 .. 9.75 after the edge
          case ($urandom % 4)
            0: tl = 0.5 * (1 + $urandom % 6);    // short glitch, usually no clock edge inside
            1: tl = 0.5 * (1 + $urandom % 20);
            2: tl = 10.0 * (1 + $urandom % 3) + 0.5 * ($urandom % 10);
            default: tl = 0.5 * (1 + $urandom % 60);
          endcase
          #(ta);
          rst_n = 1'b0;
          #(tl);
          rst_n = 1'b1;
        end
      end
    end
  end

  // ---------------------------------------------------------------- random traffic
  function automatic [W-1:0] rdata(input integer dummy);
    begin
      rdata = $urandom;
    end
  endfunction
  task automatic traffic(input integer ncyc, input integer dens);
    integer i;
    begin
      for (i = 0; i < ncyc; i = i + 1) begin
        @(posedge clk); #1;
        valid_a = (($urandom % 100) < dens);
        data_a  = rdata(0);
      end
    end
  endtask
  task automatic bursts(input integer nb);
    integer i, n;
    begin
      for (i = 0; i < nb; i = i + 1) begin
        n = 1 + $urandom % 9;
        repeat (n) step(1'b1, rdata(0));
        idle(1 + $urandom % 6);
      end
    end
  endtask

  integer j, kk;
  initial begin
    // initial asynchronous reset (rst_n falls at t=2, between clock edges)
    #2; rst_n = 1'b0; chk_en = 1'b1; valid_a = 1'b1; data_a = 1'b1;
    @(posedge clk); @(posedge clk); #1.25; rst_n = 1'b1;     // released between edges, valid_a is high
    // --- directed ---
    // valid_a held high with random bits from before the end of reset: the first edge after the release
    // does not receive (ready_a still 0), so the first word starts one bit later
    for (j = 0; j < 30; j = j + 1) step(1, $urandom);
    idle(3);
    // words with known patterns, back to back (first received bit = LSB)
    for (j = 0; j < 6; j = j + 1) step(1, (j == 0));            // 000001
    for (j = 0; j < 6; j = j + 1) step(1, (j == 5));            // 100000
    for (j = 0; j < 6; j = j + 1) step(1, 1'b1);                // 111111
    for (j = 0; j < 6; j = j + 1) step(1, 1'b0);                // 000000
    for (j = 0; j < 6; j = j + 1) step(1, (j % 2 == 0));        // 010101
    for (j = 0; j < 6; j = j + 1) step(1, (j % 2 == 1));        // 101010
    for (j = 0; j < 6; j = j + 1) step(1, (j == 2));            // 000100
    for (j = 0; j < 6; j = j + 1) step(1, (j != 3));            // 110111
    idle(4);
    // idle gaps (garbage on data_a while valid_a is low) inside words
    for (j = 0; j < 18; j = j + 1) begin step(1, $urandom); idle(1 + (j % 3)); end
    idle(3);
    for (j = 0; j < 24; j = j + 1) begin step(1, $urandom); if (j % 4 == 1) idle(2); end
    idle(3);

    // --- directed reset tests ---
    // reset (glitch without any clock edge) after k received bits, k = 0..13; valid_a stays high afterwards,
    // so the bit presented at the first edge after the glitch is not received (ready_a is 0), partial word discarded
    for (kk = 0; kk <= 13; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(1, $urandom, 3.25 + 0.5 * (kk % 4), 2.0 + 0.5 * (kk % 3));
      for (j = 0; j < 20; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // same, with valid_a low during the glitch cycle and the following cycle
    for (kk = 0; kk <= 13; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(0, $urandom, 2.25 + 0.5 * (kk % 5), 1.0 + 0.5 * (kk % 3));
      step(0, $urandom);
      for (j = 0; j < 14; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset held over several edges while valid_a is high, released between edges
    for (kk = 0; kk <= 13; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(1, $urandom, 1.5 + 0.5 * (kk % 5), 10.0 * (1 + kk % 3) + 0.5 * (kk % 7));
      for (j = 0; j < 20; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset while valid_b is high (right after the sampling edge of the sixth bit)
    for (kk = 0; kk < 4; kk = kk + 1) begin
      for (j = 0; j < 6; j = j + 1) step(1, $urandom);
      stepR(kk[0], $urandom, 1.25 + 2.0 * kk, 2.0);
      for (j = 0; j < 14; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset low across the edge that samples the sixth bit
    for (j = 0; j < 5; j = j + 1) step(1, $urandom);
    stepR(1, $urandom, 7.25, 5.5);
    for (j = 0; j < 14; j = j + 1) step(1, $urandom);
    idle(2);
    // release a hair before an edge that samples a valid bit (ready_a still rises only at that edge)
    for (j = 0; j < 3; j = j + 1) step(1, $urandom);
    stepR(1, $urandom, 1.5, 7.75);
    for (j = 0; j < 14; j = j + 1) step(1, $urandom);
    idle(3);
    // reset during idle
    stepR(0, 1'b0, 4.25, 3.0); idle(3);
    for (j = 0; j < 12; j = j + 1) step(1, $urandom);
    idle(3);

    // --- random traffic, no random resets ---
    traffic(600, 100);
    traffic(600, 50);
    traffic(600, 10);
    traffic(400, 90);
    traffic(600, 70);
    bursts(200);
    // --- random traffic with random asynchronous resets ---
    auto_en = 1'b1; auto_mean = 30;
    traffic(1500, 100);
    traffic(1500, 70);
    traffic(1500, 50);
    auto_mean = 10;
    traffic(1500, 90);
    traffic(1500, 30);
    traffic(1000, 100);
    auto_mean = 4;
    traffic(1500, 60);
    for (j = 0; j < 100; j = j + 1) begin
      bursts(1);
    end
    auto_mean = 60;
    traffic(1500, 100);
    auto_en = 1'b0;
    #50;
    traffic(300, 100);
    idle(10);
    #20;
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule

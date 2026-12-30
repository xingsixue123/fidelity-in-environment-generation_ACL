`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg rst  = 1'b1;
  reg data = 1'b0;

  wire flag_r, flag_d;

  RefModule ref0 (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
  TopModule dut0 (.clk(clk), .rst(rst), .data(data), .flag(flag_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (flag_r !== flag_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst=%b data=%b : ref flag=%b dut flag=%b",
                     $time, ph, rst, data, flag_r, flag_d);
        end
      end
    end
  endtask

  // four compare points per clock period
  always @(posedge clk) begin
    #0.5 check(0);
    #3.5 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end

  // extra compare shortly after every reset edge (asynchronous behaviour: flag must be 0 at once)
  always @(negedge rst) begin
    #0.25 check(4);
    #0.5  check(5);
  end
  // and after every data change (flag is a function of the registered state only)
  always @(data) begin
    #0.25 check(6);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus
  task automatic put(input b);
    begin @(posedge clk); #1; data = b; end
  endtask
  task automatic rnd(input integer n, input integer dens);   // dens = % of ones
    integer i;
    begin for (i = 0; i < n; i = i + 1) put(($urandom % 100) < dens); end
  endtask
  task automatic ones(input integer n);
    integer i;
    begin for (i = 0; i < n; i = i + 1) put(1'b1); end
  endtask
  task automatic zeros(input integer n);
    integer i;
    begin for (i = 0; i < n; i = i + 1) put(1'b0); end
  endtask

  // asynchronous reset: assert t_a ns after the last posedge+1 ref (i.e. called at posedge+1),
  // total low time len ns; data is held
  task automatic arst(input real t_a, input real len);
    begin
      #(t_a);
      rst = 1'b0;
      #(len);
      rst = 1'b1;
    end
  endtask

  // random reset thread (async, any sub-cycle phase, short glitches and multi-cycle holds)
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
          ta = 1.25 + 0.5 * k;
          case ($urandom % 4)
            0: tl = 0.5 * (1 + $urandom % 6);
            1: tl = 0.5 * (1 + $urandom % 20);
            2: tl = 10.0 * (1 + $urandom % 3) + 0.5 * ($urandom % 10);
            default: tl = 0.5 * (1 + $urandom % 60);
          endcase
          #(ta);
          rst = 1'b0;
          #(tl);
          rst = 1'b1;
        end
      end
    end
  end

  integer i, j, n;
  initial begin
    // reset applied before the first edge (falls between edges), compared from then on
    #2; rst = 1'b0; chk_en = 1'b1;
    @(posedge clk); @(posedge clk); #1.25; rst = 1'b1;
    zeros(3);

    // --- every state, every input, in order ---
    ones(1); zeros(3); ones(1); zeros(2); ones(1); zeros(2); ones(1); zeros(3);   // S0->S1->S2->S3->S4
    ones(1); zeros(1); ones(4); zeros(2); ones(1); zeros(1);
    // S4 --1--> S1 and S4 --0--> S0
    ones(4); ones(1); zeros(2); ones(2); zeros(1);
    ones(4); zeros(1); zeros(3); ones(5); ones(5); zeros(5);
    // paths through the table
    for (i = 0; i < 6; i = i + 1) begin
      zeros(i); ones(1); zeros(i); ones(1); zeros(i); ones(1); zeros(i); ones(1); zeros(i); ones(i + 1);
    end
    for (i = 0; i < 400; i = i + 1) begin   // all 9-bit data words
      for (j = 8; j >= 0; j = j - 1) put(i[j]);
    end

    // --- directed reset tests (async: flag must drop at once and state must return to S0) ---
    ones(4); #1.5;                        // in S4, flag high, assert reset mid-cycle (no clock edge inside the pulse)
    rst = 1'b0; #2.0; rst = 1'b1;
    zeros(3); ones(2); zeros(2);
    ones(4); #3.0; rst = 1'b0; #4.0; rst = 1'b1;     // reset pulse that ends before the next edge
    ones(1); zeros(1); ones(1); zeros(3);
    ones(3); #6.0; rst = 1'b0; #1.0; rst = 1'b1;     // reset in S3
    ones(1); zeros(2); ones(2); zeros(2);
    ones(4); #7.5; rst = 1'b0; #14.0; rst = 1'b1;    // reset spanning an edge in S4 -> S0
    put(1'b1); put(1'b1); put(1'b0); zeros(3);
    ones(2); #0.5; rst = 1'b0; #25.0; rst = 1'b1;    // held over 2-3 edges with data 1
    ones(2); zeros(2);
    ones(4); #8.5; rst = 1'b0; #0.75; rst = 1'b1;    // short glitch just before an edge (no edge inside)
    ones(1); zeros(2); ones(3); zeros(2);
    // reset released right before an edge that carries data=1 / data=0
    ones(2); #0.5; rst = 1'b0; #8.0; rst = 1'b1; put(1'b1); ones(3); zeros(2);
    ones(3); #0.5; rst = 1'b0; #8.0; rst = 1'b1; put(1'b0); ones(4); zeros(2);
    // reset asserted at the same time data changes (posedge+1)
    ones(2); @(posedge clk); #1; data = 1'b1; rst = 1'b0; #6.0; rst = 1'b1; ones(4); zeros(3);
    // reset held for many cycles while data toggles
    ones(1); rst = 1'b0; rnd(10, 50); #3.0; rst = 1'b1; ones(4); zeros(3);

    // --- random streams without resets ---
    rnd(3000, 50);
    rnd(2000, 80);
    rnd(2000, 20);
    rnd(1500, 95);
    // --- random streams with random async resets ---
    auto_en = 1'b1; auto_mean = 30;
    rnd(3000, 50);
    rnd(2000, 85);
    rnd(2000, 30);
    auto_mean = 8;
    rnd(3000, 60);
    rnd(1500, 90);
    auto_mean = 3;
    rnd(2000, 70);
    auto_en = 1'b0;
    #50;
    rnd(500, 50);
    zeros(5);
    #20;
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule

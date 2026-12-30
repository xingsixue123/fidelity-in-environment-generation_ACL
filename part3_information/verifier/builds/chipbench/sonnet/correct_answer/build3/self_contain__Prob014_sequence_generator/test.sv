`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg rst_n = 1'b1;

  wire data_r, data_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .data(data_r));
  TopModule dut0 (.clk(clk), .rst_n(rst_n), .data(data_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if (data_r !== data_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst_n=%b : ref data=%b dut data=%b", $time, ph, rst_n, data_r, data_d);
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
  // extra compares right after every reset assertion (asynchronous: data must be 0 at once)
  always @(negedge rst_n) begin
    #0.25 check(4);
    #0.5  check(5);
  end
  // and right after reset release (no clock edge yet: data must still be 0)
  always @(posedge rst_n) begin
    #0.25 check(6);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ------------------------------------------------------------------ stimulus
  task automatic cycles(input integer n);
    begin repeat (n) @(posedge clk); end
  endtask

  // call right after a posedge (+0): assert reset ta ns later for len ns (async)
  task automatic rpulse(input real ta, input real len);
    begin
      #(ta);
      rst_n = 1'b0;
      #(len);
      rst_n = 1'b1;
    end
  endtask

  // random reset generator
  reg     auto_en = 1'b0;
  integer auto_mean = 20;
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
          rst_n = 1'b0;
          #(tl);
          rst_n = 1'b1;
        end
      end
    end
  end

  integer i, j, m;
  real    t0, t1;
  initial begin
    // reset asserted from time 0..., released between edges
    #2; rst_n = 1'b0; chk_en = 1'b1;
    @(posedge clk); @(posedge clk); #1.25; rst_n = 1'b1;
    cycles(40);                                         // 6+ full periods

    // reset after exactly j edges since the previous release, for every phase and many sub-cycle offsets
    for (j = 0; j < 14; j = j + 1) begin
      for (m = 0; m < 6; m = m + 1) begin
        cycles(j);
        t0 = 0.5 + 1.75 * m;                           // 0.5 ... 9.25 after the edge
        t1 = (m % 3 == 0) ? 0.5 : (m % 3 == 1) ? 3.0 : 13.0 + 7.0 * m;
        rpulse(t0, t1);
        cycles(2 + (m % 3));
        cycles(9);
      end
    end
    // long reset holds
    for (j = 0; j < 8; j = j + 1) begin
      cycles(j + 1); rpulse(2.5, 10.0 * (j + 1) + 3.0); cycles(15);
    end
    // reset released exactly just before / after an edge
    for (j = 0; j < 8; j = j + 1) begin
      cycles(j + 1); rpulse(1.0, 8.5); cycles(10);     // released 0.5 ns before the next edge
      cycles(j + 1); rpulse(1.0, 9.25); cycles(10);    // released 0.25 ns before the next edge
      cycles(j + 1); rpulse(1.0, 9.75); cycles(10);
      cycles(j + 1); rpulse(1.0, 10.25); cycles(10);   // released 0.25 ns after the edge
    end
    // glitches just before and just after an edge
    for (j = 0; j < 8; j = j + 1) begin
      cycles(j + 1); rpulse(8.5, 0.75); cycles(8);
      cycles(j + 1); rpulse(9.25, 0.25); cycles(8);
      cycles(j + 1); rpulse(9.75, 0.125); cycles(8);   // released 0.125 ns before the edge
    end

    // random resets
    auto_en = 1'b1; auto_mean = 12;
    cycles(3000);
    auto_mean = 5;
    cycles(3000);
    auto_mean = 2;
    cycles(2000);
    auto_mean = 40;
    cycles(3000);
    auto_en = 1'b0;
    #50;
    cycles(60);
    #20;
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule

`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst_n = 1'b1;
  wire [3:0] q_ref, q_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .Q(q_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .Q(q_dut));

  reg [31:0] seed = 32'h5EED0031;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [3:0] r, input [3:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 4; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(q_ref, q_dut)) begin
        errors = errors + 1;
        if (errors <= 10) $display("MISMATCH t=%0t rst_n=%b ref=%b dut=%b", $time, rst_n, q_ref, q_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r);
    begin
      @(posedge clk); #2;
      rst_n = r;
    end
  endtask
  task automatic run(input integer n);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1);
    end
  endtask
  task automatic glitch;
    begin
      @(posedge clk); #2;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  task automatic late_reset(input integer n);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0);
      cyc(1);
    end
  endtask
  task automatic reset_n(input integer n);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0);
      cyc(1);
    end
  endtask
  task automatic run_to(input [3:0] v);
    integer j;
    begin
      j = 0;
      while (q_ref !== v && j < 20) begin cyc(1); j = j + 1; end
    end
  endtask

  integer k, n;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0); cyc(0);
    cyc(1);
    run(40);                          // 5 full periods
    // reset from every state of the sequence, with several kinds of reset
    for (k = 0; k < 8; k = k + 1) begin
      run_to(4'b0000); run(k); reset_n(1); run(10);
      run_to(4'b0000); run(k); glitch;     run(10);
      run_to(4'b0000); run(k); late_reset(1); run(10);
      run_to(4'b0000); run(k); reset_n(3); run(10);
      run_to(4'b0000); run(k); late_reset(2); run(3);
      run_to(4'b0000); run(k + 1); cyc(0); cyc(1); cyc(0); cyc(1); run(10);
    end
    // reset in two consecutive cycles then in every other cycle
    for (k = 0; k < 20; k = k + 1) begin run(1); cyc(0); end
    cyc(1); run(10);
    // random phase
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      case (r[6:0])
        7'd0:   cyc(0);
        7'd1:   glitch;
        7'd2:   late_reset(1 + r[8:7]);
        7'd3:   begin cyc(0); cyc(0); end
        default: cyc(1);
      endcase
      if (rst_n === 1'b0) cyc(1);
    end
    run(20);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg  rst_n = 1'b1;
  reg  mode = 1'b0;
  wire [3:0] number_ref, number_dut;
  wire       zero_ref, zero_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

  reg [31:0] seed = 32'h5EED0028;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [4:0] r, input [4:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 5; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({zero_ref, number_ref}, {zero_dut, number_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b mode=%b ref(n,z)=%0d,%b dut=%0d,%b", $time, rst_n, mode,
                   number_ref, zero_ref, number_dut, zero_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r, input m);
    begin
      @(posedge clk); #2;
      rst_n = r; mode = m;
    end
  endtask
  task automatic run(input integer n, input m);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1, m);
    end
  endtask
  task automatic glitch(input m);
    begin
      @(posedge clk); #2;
      mode = m;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  task automatic late_reset(input integer n, input m);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0, m);
      cyc(1, m);
    end
  endtask
  task automatic reset_n(input integer n, input m);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0, m);
      cyc(1, m);
    end
  endtask
  // run (bounded) until reference number == v
  task automatic run_to(input integer v, input m);
    integer j;
    begin
      j = 0;
      while (number_ref !== v && j < 40) begin cyc(1, m); j = j + 1; end
    end
  endtask

  integer k, n;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 1); cyc(0, 0);
    cyc(1, 1);
    run(35, 1);                      // up: 0..9 wrap several times
    run(35, 0);                      // down: 9..0 wrap
    run(15, 1);
    cyc(1, 0); run(12, 0); run(12, 1); run(3, 0);
    // mode flipping every cycle and every 2 / 3 cycles
    for (k = 0; k < 40; k = k + 1) cyc(1, k[0]);
    for (k = 0; k < 60; k = k + 1) cyc(1, (k / 2) % 2);
    for (k = 0; k < 60; k = k + 1) cyc(1, (k / 3) % 2);
    // behaviour around zero for each direction combination
    run_to(0, 1); run(3, 1); run_to(0, 0); run(3, 0);
    run_to(1, 0); run(1, 1); run(1, 0); run(4, 1);
    run_to(1, 1); run(1, 0); run(1, 0); run(1, 1); run(1, 1);
    run_to(9, 1); cyc(1, 0); cyc(1, 0); cyc(1, 1); cyc(1, 1); run(3, 1);
    run_to(0, 0); cyc(1, 1); cyc(1, 1); cyc(1, 0); cyc(1, 0); cyc(1, 0);
    run_to(0, 1); cyc(1, 0); cyc(1, 0); cyc(1, 0); run(3, 1);
    // resets at every value / both modes / all kinds
    for (k = 0; k < 10; k = k + 1) begin
      run_to(k, 1);  reset_n(1, 1); run(4, 1);
      run_to(k, 0);  reset_n(1, 0); run(4, 0);
      run_to(k, 1);  glitch(1); run(3, 0);
      run_to(k, 0);  glitch(0); run(3, 1);
      run_to(k, 1);  late_reset(2, 1); run(3, 0);
      run_to(k, 0);  late_reset(1, 0); run(3, 1);
    end
    // reset just after number becomes 0 (zero flag in flight), and with zero already high
    run_to(0, 1); reset_n(1, 0); run(3, 0);
    run_to(1, 0); cyc(1, 0); cyc(0, 0); cyc(1, 0); run(3, 0);
    run_to(0, 0); cyc(0, 0); cyc(1, 1); run(5, 1);
    // random phase
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      case (r[7:0])
        8'd0:         cyc(0, r[8]);
        8'd1:         glitch(r[8]);
        8'd2:         late_reset(1 + r[9], r[8]);
        8'd3:         begin cyc(0, r[8]); cyc(0, r[9]); end
        default:      cyc(1, (r[19:16] < 4'd7) ? r[8] : mode);
      endcase
      if (rst_n === 1'b0) cyc(1, r[20]);
    end
    run(20, 1);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

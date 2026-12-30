`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n = 1'b1;
  reg  [3:0] a = 4'd0, b = 4'd0;
  wire [7:0] out_ref, out_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .mul_a(a), .mul_b(b), .mul_out(out_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .mul_a(a), .mul_b(b), .mul_out(out_dut));

  reg [31:0] seed = 32'h5EED0032;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [7:0] r, input [7:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 8; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(out_ref, out_dut)) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b a=%0d b=%0d ref=%0d dut=%0d", $time, rst_n, a, b, out_ref, out_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r, input [3:0] ia, input [3:0] ib);
    begin
      @(posedge clk); #2;
      a = ia; b = ib; rst_n = r;
    end
  endtask
  task automatic rcyc;   // random operands
    reg [31:0] q;
    begin
      q = $random(seed);
      cyc(1, q[3:0], q[7:4]);
    end
  endtask
  task automatic glitch(input [3:0] ia, input [3:0] ib);
    begin
      @(posedge clk); #2;
      a = ia; b = ib;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  task automatic late_reset(input integer n, input [3:0] ia, input [3:0] ib);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0, ia, ib);
      cyc(1, ia, ib);
    end
  endtask
  task automatic reset_n(input integer n, input [3:0] ia, input [3:0] ib);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0, ia, ib);
      cyc(1, ia, ib);
    end
  endtask

  integer i, j, k, n;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 4'd15, 4'd15); cyc(0, 4'd7, 4'd9);
    cyc(1, 4'd3, 4'd5);
    // every operand pair back-to-back (new inputs every cycle)
    for (i = 0; i < 16; i = i + 1)
      for (j = 0; j < 16; j = j + 1)
        cyc(1, i[3:0], j[3:0]);
    for (i = 0; i < 16; i = i + 1)
      for (j = 0; j < 16; j = j + 1)
        cyc(1, j[3:0], i[3:0]);
    // same operands held several cycles, then zeros, bubbles between operations
    cyc(1, 4'd15, 4'd15); cyc(1, 4'd15, 4'd15); cyc(1, 4'd15, 4'd15); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0);
    cyc(1, 4'd9, 4'd13); cyc(1, 0, 0); cyc(1, 4'd11, 4'd7); cyc(1, 0, 4'd15); cyc(1, 4'd15, 0); cyc(1, 4'd1, 4'd1); cyc(1, 0, 0); cyc(1, 0, 0);
    cyc(1, 4'd8, 4'd8); cyc(1, 4'd8, 4'd0); cyc(1, 4'd0, 4'd8); cyc(1, 4'd1, 4'd8); cyc(1, 4'd8, 4'd1); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0);
    // resets with data in flight in both pipeline stages (inputs held non-zero through reset)
    for (k = 0; k < 24; k = k + 1) begin
      cyc(1, 4'd15, 4'd15); cyc(1, 4'd14, 4'd13); cyc(1, 4'd13, 4'd11);
      case (k % 6)
        0: reset_n(1, 4'd15, 4'd15);
        1: reset_n(2, 4'd9, 4'd9);
        2: glitch(4'd15, 4'd14);
        3: late_reset(1, 4'd12, 4'd7);
        4: begin cyc(0, 4'd5, 4'd5); cyc(1, 4'd5, 4'd5); cyc(0, 4'd5, 4'd5); cyc(1, 4'd6, 4'd6); end
        5: late_reset(2, 4'd10, 4'd10);
      endcase
      cyc(1, 4'd15, 4'd15); cyc(1, 4'd14, 4'd14); cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0);
    end
    // reset in the middle of a stream (random operands)
    for (k = 0; k < 60; k = k + 1) begin
      n = $random(seed) & 7;
      repeat (n) rcyc;
      r = $random(seed);
      case (k % 3)
        0: reset_n(1, r[3:0], r[7:4]);
        1: glitch(r[3:0], r[7:4]);
        2: late_reset(1, r[3:0], r[7:4]);
      endcase
      repeat (4) rcyc;
    end
    // random phase with occasional resets
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      case (r[7:0])
        8'd0:    cyc(0, r[11:8], r[15:12]);
        8'd1:    glitch(r[11:8], r[15:12]);
        8'd2:    late_reset(1 + r[9:8], r[19:16], r[23:20]);
        8'd3:    begin cyc(0, r[11:8], r[15:12]); cyc(0, r[19:16], r[23:20]); end
        default: begin
          if (r[31:28] < 4'd4) cyc(1, 4'd0, r[15:12]);
          else if (r[31:28] < 4'd6) cyc(1, r[11:8], 4'd0);
          else if (r[31:28] == 4'd6) cyc(1, 4'hF, 4'hF);
          else cyc(1, r[11:8], r[15:12]);
        end
      endcase
      if (rst_n === 1'b0) cyc(1, r[27:24], r[31:28]);
    end
    repeat (5) rcyc;
    cyc(1, 0, 0); cyc(1, 0, 0); cyc(1, 0, 0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

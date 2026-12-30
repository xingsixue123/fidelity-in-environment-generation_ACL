`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [7:0] A;
  reg [7:0] B;
  reg vld_in;
  wire [15:0] lcm_out_ref;
  wire [15:0] lcm_out_dut;
  wire [7:0] mcd_out_ref;
  wire [7:0] mcd_out_dut;
  wire vld_out_ref;
  wire vld_out_dut;
    integer i, k;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({lcm_out_ref,mcd_out_ref,vld_out_ref} !== {lcm_out_dut,mcd_out_dut,vld_out_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
  initial begin
    rst_n = 1'b0;
    A = 8'd0;
    B = 8'd0;
    vld_in = 1'b0;
    A=0; B=0; vld_in=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<16;i=i+1) begin
      @(negedge clk);
      case (i)
        0: begin A=8'd12; B=8'd18; end
        1: begin A=8'd7; B=8'd5; end
        2: begin A=8'd0; B=8'd9; end
        3: begin A=8'd9; B=8'd0; end
        4: begin A=8'd0; B=8'd0; end
        5: begin A=8'd255; B=8'd1; end
        6: begin A=8'd1; B=8'd255; end
        7: begin A=8'd255; B=8'd255; end
        default: begin A=$urandom; B=$urandom; end
      endcase
      vld_in=1; #1 check;
      @(negedge clk); vld_in=0; #1 check;
      for (k=0;k<600;k=k+1) begin @(negedge clk); #1 check; end
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #3000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule

`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,vld_in; reg [7:0] A,B;
  wire [15:0] lcm_r,lcm_d; wire [7:0] mcd_r,mcd_d; wire vld_r,vld_d;
  integer errors=0,samples=0,k,j;
  reg [7:0] av[0:29]; reg [7:0] bv[0:29];
  RefModule r(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_r),.mcd_out(mcd_r),.vld_out(vld_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.A(A),.B(B),.vld_in(vld_in),.lcm_out(lcm_d),.mcd_out(mcd_d),.vld_out(vld_d));
  task check; begin #1; samples=samples+1;
    if({lcm_r,mcd_r,vld_r}!=={lcm_d,mcd_d,vld_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t A=%d B=%d ref=%h/%h/%b dut=%h/%h/%b",$time,A,B,lcm_r,mcd_r,vld_r,lcm_d,mcd_d,vld_d); end
  end endtask
  always @(posedge clk) check;
  integer guard;
  initial begin
    av[0]=8'd12; bv[0]=8'd18;
    av[1]=8'd7;  bv[1]=8'd5;
    av[2]=8'd1;  bv[2]=8'd1;
    av[3]=8'd0;  bv[3]=8'd9;
    av[4]=8'd9;  bv[4]=8'd0;
    av[5]=8'd0;  bv[5]=8'd0;
    av[6]=8'd255;bv[6]=8'd254;
    av[7]=8'd100;bv[7]=8'd75;
    av[8]=8'd64; bv[8]=8'd48;
    av[9]=8'd17; bv[9]=8'd31;
    for(j=10;j<30;j=j+1) begin av[j]=$urandom; bv[j]=$urandom; end
    rst_n=0; vld_in=0; A=0; B=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    for(j=0;j<30;j=j+1) begin
      @(negedge clk); A=av[j]; B=bv[j]; vld_in=1;
      @(negedge clk); vld_in=0;
      guard=0;
      while(!vld_r && guard<2000) begin @(posedge clk); guard=guard+1; end
      @(negedge clk);
    end
    repeat(5) @(negedge clk);
    $finish;
  end
  initial begin #5000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule

`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n,data,data_valid; wire match_r,match_d;
  integer errors=0,samples=0,k;
  reg [3:0] pat;
  RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_d));
  task check; begin #1; samples=samples+1;
    if(match_r!==match_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t d=%b v=%b ref=%b dut=%b",$time,data,data_valid,match_r,match_d); end
  end endtask
  always @(posedge clk) check;
  task automatic bit_in; input x,v; begin @(negedge clk); data=x; data_valid=v; end endtask
  initial begin
    rst_n=0; data=0; data_valid=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1;
    pat=4'b0110; for(k=0;k<4;k=k+1) bit_in(pat[3-k],1);
    bit_in(0,0); bit_in(1,0); bit_in(0,0);
    pat=4'b0110; bit_in(pat[3],1); bit_in(pat[2],1); bit_in(1,0); bit_in(0,0); bit_in(pat[1],1); bit_in(pat[0],1);
    repeat(3) bit_in(0,1);
    for(k=0;k<3500;k=k+1) bit_in($urandom,$urandom);
    @(negedge clk); rst_n=0; data=1; data_valid=1; repeat(2) @(negedge clk);
    @(negedge clk); rst_n=1; repeat(20) bit_in($urandom,$urandom);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule

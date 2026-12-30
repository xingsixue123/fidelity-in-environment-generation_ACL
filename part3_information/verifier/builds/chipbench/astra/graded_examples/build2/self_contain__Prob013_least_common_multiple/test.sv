`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst_n;
reg [7:0] A;
reg [7:0] B;
reg vld_in;
wire [15:0] lcm_out_ref, lcm_out_dut;
wire [7:0] mcd_out_ref, mcd_out_dut;
wire vld_out_ref, vld_out_dut;
RefModule oracle(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
wire [24:0] expected = {lcm_out_ref, mcd_out_ref, vld_out_ref};
wire [24:0] actual = {lcm_out_dut, mcd_out_dut, vld_out_dut};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step;
    begin
      #2; check(); clk=1; #2; check(); clk=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst_n=0; #1; check();
      rst_n=1; #1; check(); step(); rst_n=0; #1; check();
      step(); step(); checking=1; check();
      rst_n=1; #1; check();
    end
endtask
task transaction(input [7:0] aa,bb);
 integer t;
 begin
 A=aa;B=bb;vld_in=1;step();vld_in=0;t=0;
 while(!vld_out_ref && t<260)begin A=rnd();B=rnd();step();t=t+1;end
 if(t==260)begin errors=errors+1;$display("Oracle transaction did not complete");end
 step();
 end
endtask
initial begin
clk='0; rst_n='0; A='0; B='0; vld_in='0;
rst_n=1; #1; reset_dut();

for(i=0;i<17;i=i+1)for(k=0;k<17;k=k+1)transaction(i,k);
transaction(255,1);transaction(254,255);transaction(255,255);transaction(128,64);
for(i=0;i<130;i=i+1)transaction(rnd(),rnd());
A=255;B=1;vld_in=1;step();vld_in=0;repeat(11)step();reset_dut();transaction(21,14);
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

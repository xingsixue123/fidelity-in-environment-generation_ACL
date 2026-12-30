`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk_in;
reg rst;
wire clk_out_ref, clk_out_dut;
RefModule oracle(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_ref));
TopModule dut(.clk_in(clk_in), .rst(rst), .clk_out(clk_out_dut));
wire [0:0] expected = {clk_out_ref};
wire [0:0] actual = {clk_out_dut};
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
      #2; check(); clk_in=1; #2; check(); clk_in=0; #2; check();
    end
endtask
task reset_dut;
    begin
      rst=0; #1; check();
      rst=1; #1; check(); step(); rst=0; #1; check();
      step(); step(); checking=1; check();
      rst=1; #1; check();
    end
endtask

initial begin
clk_in='0; rst='0;
rst=1; #1; reset_dut();

repeat(3)step();reset_dut();
repeat(2000)step();reset_dut();repeat(300)step();
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

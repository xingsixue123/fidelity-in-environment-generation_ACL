`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst_n;
reg [1:0] wave_choice;
wire [4:0] wave_ref, wave_dut;
RefModule oracle(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
wire [4:0] expected = {wave_ref};
wire [4:0] actual = {wave_dut};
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

initial begin
clk='0; rst_n='0; wave_choice='0;
rst_n=1; #1; reset_dut();

for(i=0;i<3;i=i+1)begin wave_choice=i;repeat(125)step();end
for(i=0;i<150;i=i+1)begin wave_choice=rnd()%3;repeat((rnd()%29)+1)step();if(i==71)reset_dut();end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

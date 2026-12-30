`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst_n;
reg read_en;
reg write_en;
reg [7:0] read_addr;
reg [7:0] write_addr;
reg [3:0] write_data;
wire [3:0] read_data_ref, read_data_dut;
RefModule oracle(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
wire [3:0] expected = {read_data_ref};
wire [3:0] actual = {read_data_dut};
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
clk='0; rst_n='0; read_en='0; write_en='0; read_addr='0; write_addr='0; write_data='0;
rst_n=1; #1; reset_dut();

read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;step();end
for(i=0;i<16;i=i+1)for(j=0;j<8;j=j+1)begin write_en=1;read_en=1;write_addr=j;read_addr=j;write_data=i;step();write_en=0;step();end
for(i=0;i<900;i=i+1) begin write_en=rnd();read_en=rnd();write_addr=rnd()%8;read_addr=rnd()%8;write_data=rnd(); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

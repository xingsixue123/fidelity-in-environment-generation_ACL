`timescale 1ns/1ps
module tb;
reg completed=0;
reg clk;
reg rst_n;
reg pass_request;
wire [7:0] clock_ref, clock_dut;
wire red_ref, red_dut;
wire yellow_ref, yellow_dut;
wire green_ref, green_dut;
RefModule oracle(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));
wire [10:0] expected = {clock_ref, red_ref, yellow_ref, green_ref};
wire [10:0] actual = {clock_dut, red_dut, yellow_dut, green_dut};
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
clk='0; rst_n='0; pass_request='0;
rst_n=1; #1; reset_dut();

repeat(235)step();pass_request=1;repeat(130)step();pass_request=0;
for(i=0;i<1800;i=i+1) begin pass_request=(rnd()%12==0); if(i==173 || i==417) reset_dut(); step(); end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule

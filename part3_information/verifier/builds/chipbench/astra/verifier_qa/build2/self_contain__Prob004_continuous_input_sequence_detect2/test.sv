`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic data = 0;
logic data_valid = 0;
wire match_ref;
wire match_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(1, match_ref, match_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
step; data_valid=1; data=0; step; data=1; step; data=1; step; data=0; step; data_valid=0;
#0.2; rst_n=0; #0.2; check; rst_n=1; #0.2; check;
for(i=0;i<256;i=i+1) begin
 for(j=7;j>=0;j=j-1) begin step; data_valid=1; data=(i>>j)&1; end
 step; data_valid=0;
end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1;
repeat(3000) begin step; data=random_word(); data_valid=(random_word()%4!=0); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule


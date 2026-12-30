`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic data = 0;
wire flag_ref;
wire flag_dut;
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
RefModule reference(.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
TopModule dut(.clk(clk), .rst(rst), .data(data), .flag(flag_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(1, flag_ref, flag_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst=1; #1; rst=0; #1; check; repeat(3) @(negedge clk); #2; rst=1;
    
step; data=1; repeat(4) step; data=0; #0.2; rst=0; #0.2; check; rst=1; #0.2; check;
for(i=0;i<256;i=i+1) for(j=7;j>=0;j=j-1) begin step; data=(i>>j)&1; end
step; #1; rst=0; #1; check; repeat(2) step; rst=1; repeat(300) begin step; data=random_word(); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule


`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst = 0;
logic d1 = 0;
logic d2 = 0;
logic sel = 0;
wire out1_ref;
wire out1_dut;
wire out2_ref;
wire out2_dut;
wire out3_ref;
wire out3_dut;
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
RefModule reference(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
TopModule dut(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(1, out1_ref, out1_dut)) || (!same(1, out2_ref, out2_dut)) || (!same(1, out3_ref, out3_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst=1; #1; rst=0; #1; check; repeat(3) @(negedge clk); #2; rst=1;
    
step; sel=0; d1=1; d2=0; repeat(3) step; d1=0; #0.2; rst=0; #0.2; check; rst=1; #0.2; check;
for(i=0;i<2;i=i+1) begin step; sel=i; d1=1; d2=0; repeat(30) step; d1=0; d2=1; repeat(30) step; end
repeat(1600) begin step; d1=random_word(); d2=random_word(); sel=random_word(); end
step; #1; rst=0; #1; check; repeat(2) step; rst=1; repeat(20) step;

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule


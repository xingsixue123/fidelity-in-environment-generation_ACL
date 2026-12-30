`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic valid_a = 0;
logic data_a = 0;
wire ready_a_ref;
wire ready_a_dut;
wire valid_b_ref;
wire valid_b_dut;
wire [5:0] data_b_ref;
wire [5:0] data_b_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(1, ready_a_ref, ready_a_dut)) || (!same(1, valid_b_ref, valid_b_dut)) || (!same(6, data_b_ref, data_b_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    valid_a=1;
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
valid_a=1; data_a=1; repeat(12) step;
for(i=0;i<64;i=i+1) for(j=0;j<6;j=j+1) begin step; valid_a=1; data_a=(i>>j)&1; end
repeat(1500) begin step; valid_a=(random_word()%3!=0); data_a=random_word(); end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; repeat(80) begin step; valid_a=random_word(); data_a=random_word(); end

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule


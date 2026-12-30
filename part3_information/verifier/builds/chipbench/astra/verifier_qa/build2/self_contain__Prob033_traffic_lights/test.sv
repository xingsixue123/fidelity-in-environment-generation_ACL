`timescale 1ns/1ps
module tb;
logic clk = 0;
logic rst_n = 0;
logic pass_request = 0;
wire [7:0] clock_ref;
wire [7:0] clock_dut;
wire red_ref;
wire red_dut;
wire yellow_ref;
wire yellow_dut;
wire green_ref;
wire green_dut;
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
RefModule reference(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
TopModule dut(.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));


always #5 clk=~clk;
task check;
    begin
        samples=samples+1;
        if ((!same(8, clock_ref, clock_dut)) || (!same(1, red_ref, red_dut)) || (!same(1, yellow_ref, yellow_dut)) || (!same(1, green_ref, green_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
task step; begin @(negedge clk); #2; end endtask

initial begin
    
    rst_n=1; #1; rst_n=0; #1; check; repeat(3) @(negedge clk); #2; rst_n=1;
    
repeat(240) step;
for(i=0;i<10;i=i+1) begin step; pass_request=1; repeat(13) step; pass_request=0; repeat(63) step; end
repeat(1500) begin step; pass_request=(random_word()%8==0); end
step; #1; rst_n=0; #1; check; repeat(2) step; rst_n=1; pass_request=0; repeat(160) step;

    @(posedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule


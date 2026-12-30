`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, pass_request;
    wire [7:0] clock_r, clock_d;
    wire red_r,yellow_r,green_r,red_d,yellow_d,green_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_r),.red(red_r),.yellow(yellow_r),.green(green_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.pass_request(pass_request),.clock(clock_d),.red(red_d),.yellow(yellow_d),.green(green_d));
    task check; begin
        samples=samples+1;
        if({clock_d,red_d,yellow_d,green_d}!=={clock_r,red_r,yellow_r,green_r}) begin
            if(errors<5) $display("MISMATCH at %0t: pr=%b ref=%0d/%b%b%b dut=%0d/%b%b%b",$time,pass_request,clock_r,red_r,yellow_r,green_r,clock_d,red_d,yellow_d,green_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; pass_request=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin @(negedge clk); pass_request=($urandom%3)==0; end
        @(negedge clk); rst_n=0; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

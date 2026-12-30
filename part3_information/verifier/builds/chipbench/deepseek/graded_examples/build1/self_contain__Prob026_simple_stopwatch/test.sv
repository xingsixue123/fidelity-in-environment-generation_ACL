`timescale 1ns/1ps
module tb;
    reg clk=0; always #2 clk=~clk;
    reg rst_n;
    wire [5:0] second_r, minute_r, second_d, minute_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.second(second_r),.minute(minute_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.second(second_d),.minute(minute_d));
    task check; begin
        samples=samples+1;
        if({second_d,minute_d}!=={second_r,minute_r}) begin
            if(errors<5) $display("MISMATCH at %0t: ref=%0d/%0d dut=%0d/%0d",$time,second_r,minute_r,second_d,minute_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(3800) @(negedge clk);
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

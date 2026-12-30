`timescale 1ns/1ps
module tb;
    reg clk_in=0; always #5 clk_in=~clk_in;
    reg rst;
    wire out_r, out_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.rst(rst),.clk_in(clk_in),.clk_out7(out_r));
    TopModule dut(.rst(rst),.clk_in(clk_in),.clk_out7(out_d));
    task check; begin
        samples=samples+1;
        if(out_d!==out_r) begin
            if(errors<5) $display("MISMATCH at %0t: ref=%b dut=%b",$time,out_r,out_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk_in) begin #1; check; end
    always @(negedge clk_in) begin #1; check; end
    initial begin
        rst=0;
        repeat(2) @(negedge clk_in);
        @(negedge clk_in); rst=1;
        for(i=0;i<200;i=i+1) @(negedge clk_in);
        @(negedge clk_in); rst=0; #1; check;
        repeat(3) @(negedge clk_in);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

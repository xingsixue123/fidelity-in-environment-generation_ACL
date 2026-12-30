`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst, data;
    wire flag_r, flag_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst(rst),.data(data),.flag(flag_r));
    TopModule dut(.clk(clk),.rst(rst),.data(data),.flag(flag_d));
    task check; begin
        samples=samples+1;
        if(flag_d!==flag_r) begin
            if(errors<5) $display("MISMATCH at %0t: data=%b ref=%b dut=%b",$time,data,flag_r,flag_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst=0; data=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst=1;
        for(i=0;i<2000;i=i+1) begin @(negedge clk); data=$urandom; end
        @(negedge clk); rst=0; #1;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

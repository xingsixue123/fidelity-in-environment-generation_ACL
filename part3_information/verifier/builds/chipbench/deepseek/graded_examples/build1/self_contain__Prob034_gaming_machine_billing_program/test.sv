`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, set, boost;
    reg [9:0] money;
    wire [9:0] remain_r, remain_d;
    wire yellow_r, red_r, yellow_d, red_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_r),.yellow(yellow_r),.red(red_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.money(money),.set(set),.boost(boost),.remain(remain_d),.yellow(yellow_d),.red(red_d));
    task check; begin
        samples=samples+1;
        if({remain_d,yellow_d,red_d}!=={remain_r,yellow_r,red_r}) begin
            if(errors<5) $display("MISMATCH at %0t: money=%0d set=%b boost=%b ref=%0d/%b/%b dut=%0d/%b/%b",
                $time,money,set,boost,remain_r,yellow_r,red_r,remain_d,yellow_d,red_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; money=0; set=0; boost=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<1500;i=i+1) begin
            @(negedge clk); money=$urandom%40; set=($urandom%5)==0; boost=$urandom;
        end
        // Stable warning-indicator phase: hold a small positive balance.
        @(negedge clk); money=5; set=1; boost=0;
        for(i=0;i<6;i=i+1) begin @(negedge clk); money=0; set=1; boost=0; end
        @(negedge clk); money=0; set=0; boost=1;
        for(i=0;i<6;i=i+1) begin @(negedge clk); money=0; set=0; boost=1; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

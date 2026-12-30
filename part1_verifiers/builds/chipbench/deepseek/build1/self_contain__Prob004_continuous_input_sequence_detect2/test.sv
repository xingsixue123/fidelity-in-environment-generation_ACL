`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data,data_valid; wire match_r,match_d;
    wire all_r=match_r, all_d=match_d;
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.data_valid(data_valid),.match(match_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b dv=%b d=%b ref=%b dut=%b",$time,rst_n,data_valid,data,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;data=0;data_valid=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        // explicit 0110 with valid high
        @(negedge clk); data_valid=1; data=0;
        @(negedge clk); data=1;
        @(negedge clk); data=1;
        @(negedge clk); data=0;
        @(negedge clk); data=1;
        repeat(4) @(negedge clk);
        // invalid gaps during pattern: 01, invalid, 10
        @(negedge clk); data=0; data_valid=1;
        @(negedge clk); data=1;
        @(negedge clk); data=1; data_valid=0;
        @(negedge clk); data=1;
        @(negedge clk); data=0; data_valid=1;
        repeat(4) @(negedge clk);
        for(i=0;i<4000;i=i+1) begin
            @(negedge clk); data=$urandom; data_valid=($urandom%4!=0); if(i%900==0) rst_n=($urandom%6==0);
        end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule

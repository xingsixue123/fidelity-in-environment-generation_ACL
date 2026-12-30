`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,data; wire match_r,not_r,match_d,not_d;
    wire [1:0] all_r={match_r,not_r}, all_d={match_d,not_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.data(data),.match(match_r),.not_match(not_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.data(data),.match(match_d),.not_match(not_d));
    integer errors=0,samples=0,i;
    reg [5:0] pat=6'b011100;
    reg [5:0] npat1=6'b101010;
    reg [5:0] npat2=6'b001100;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b data=%b ref=%b dut=%b",$time,rst_n,data,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;data=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1; data=pat[5];
        // matching group (first bit already driven on the release edge)
        for(i=4;i>=0;i=i-1) begin @(negedge clk); data=pat[i]; end
        // non-matching group immediately following
        for(i=5;i>=0;i=i-1) begin @(negedge clk); data=npat1[i]; end
        // match then nonmatch back-to-back groups
        for(i=5;i>=0;i=i-1) begin @(negedge clk); data=pat[i]; end
        for(i=5;i>=0;i=i-1) begin @(negedge clk); data=npat2[i]; end
        repeat(4) @(negedge clk);
        for(i=0;i<3000;i=i+1) begin @(negedge clk); data=$urandom; if(i%800==0) rst_n=($urandom%5==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule

`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,d1,d2,sel; wire out1_r,out2_r,out3_r,out1_d,out2_d,out3_d;
    wire [2:0] all_r={out1_r,out2_r,out3_r}, all_d={out1_d,out2_d,out3_d};
    RefModule r(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_r),.out2(out2_r),.out3(out3_r));
    TopModule d(.clk(clk),.rst(rst),.d1(d1),.d2(d2),.sel(sel),.out1(out1_d),.out2(out2_d),.out3(out3_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b d1=%b d2=%b sel=%b ref=%b dut=%b",$time,rst,d1,d2,sel,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    always @(negedge clk) begin #1; check; end
    initial begin
        rst=0;d1=0;d2=0;sel=0; repeat(4) @(negedge clk);
        @(negedge clk); rst=1;
        // insert 0.5 x 3 for beverage 1 -> exact
        repeat(3) begin @(negedge clk); d1=1; d2=0; end
        @(negedge clk); d1=0; d2=0; sel=0;
        repeat(3) @(negedge clk);
        // insert 1 x 3 for beverage 2 -> change 0.5
        repeat(3) begin @(negedge clk); d1=0; d2=1; end
        @(negedge clk); d1=0; d2=0; sel=1;
        repeat(3) @(negedge clk);
        // both d1,d2 high only d1 counts
        repeat(4) begin @(negedge clk); d1=1; d2=1; end
        @(negedge clk); d1=0; d2=0;
        repeat(4) @(negedge clk);
        for(i=0;i<3000;i=i+1) begin @(negedge clk); d1=$urandom; d2=$urandom; sel=$urandom; if(i%600==0) rst=($urandom%8==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule

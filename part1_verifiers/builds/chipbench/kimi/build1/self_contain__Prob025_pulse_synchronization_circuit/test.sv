module tb;
    logic clk_fast=0,clk_slow=0,rst_n=0,data_in=0;wire r,d;integer errors=0,samples=0,i;always #1 clk_fast=~clk_fast;always #10 clk_slow=~clk_slow;
    RefModule x(.*,.data_out(r));TopModule y(.*,.data_out(d));
    always @(posedge clk_fast,negedge clk_fast,posedge clk_slow,negedge clk_slow)begin #0.1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin #5;rst_n=1;for(i=0;i<300;i=i+1)begin @(negedge clk_fast);data_in=(i%37)==0;if(i%131==0)rst_n=0;else if(i%131==2)rst_n=1;end #30;$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

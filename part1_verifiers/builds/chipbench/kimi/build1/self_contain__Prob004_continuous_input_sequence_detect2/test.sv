module tb;
    logic clk=0,rst_n=0,data=0,data_valid=0;wire r,d;integer errors=0,samples=0,i,j;reg [3:0] pat;
    always #5 clk=~clk;RefModule x(.*,.match(r));TopModule y(.*,.match(d));
    task check;begin @(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end endtask
    initial begin #1;samples=samples+1;if(r!==d)errors=errors+1;@(negedge clk);rst_n=1;
        for(j=0;j<20;j=j+1)begin pat=4'b0110;for(i=3;i>=0;i=i-1)begin @(negedge clk);data=pat[i];data_valid=1;check();end repeat(2)check();@(negedge clk);data_valid=0;check();end
        for(i=0;i<1500;i=i+1)begin @(negedge clk);data=$urandom;data_valid=$urandom;if(i%307==0)rst_n=0;else rst_n=1;check();end
    end
    initial begin wait(samples >= 1641); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

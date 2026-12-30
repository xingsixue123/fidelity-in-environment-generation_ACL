module tb;
    logic clk=0,rst_n=0,a=0;wire r,d;integer errors=0,samples=0,i,j;reg [8:0] pattern;
    always #5 clk=~clk;RefModule x(.*,.match(r));TopModule y(.*,.match(d));
    task check;begin @(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end endtask
    initial begin check();@(negedge clk);rst_n=1;
        for(j=0;j<16;j=j+1)begin pattern={3'b011,j[2:0],3'b110};for(i=8;i>=0;i=i-1)begin @(negedge clk);a=pattern[i];check();end repeat(3)check();end
        for(i=0;i<1000;i=i+1)begin @(negedge clk);a=$urandom;if(i%313==0)rst_n=0;else rst_n=1;check();end
    end
    initial begin wait(samples >= 1193); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

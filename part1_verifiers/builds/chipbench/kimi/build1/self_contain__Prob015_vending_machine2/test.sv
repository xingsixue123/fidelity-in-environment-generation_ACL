module tb;
    logic clk=0,rst=0,d1=0,d2=0,sel=0;wire [2:0] r,d;integer errors=0,samples=0,i;always #5 clk=~clk;
    RefModule x(.*,.out1(r[2]),.out2(r[1]),.out3(r[0]));TopModule y(.*,.out1(d[2]),.out2(d[1]),.out3(d[0]));
    initial for(i=0;i<1500;i=i+1)begin @(negedge clk);d1=$urandom;d2=$urandom;sel=$urandom;if(i%211==0)rst=0;else rst=1;#1;samples=samples+1;if(r!==d)errors=errors+1;@(posedge clk);#1;samples=samples+1;if(r!==d)errors=errors+1;end
    initial begin wait(samples >= 3000); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module tb;
    logic clk_in=0,rst=0;wire r,d;integer errors=0,samples=0,i;always #5 clk_in=~clk_in;
    RefModule x(.*,.clk_out7(r));TopModule y(.*,.clk_out7(d));
    task check;begin #1;samples=samples+1;if(r!==d)errors=errors+1;end endtask
    always @(posedge clk_in,negedge clk_in)check();
    initial begin #12;rst=1;for(i=0;i<300;i=i+1)begin @(negedge clk_in);if(i%71==0)rst=0;else if(i%71==2)rst=1;end #10;$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

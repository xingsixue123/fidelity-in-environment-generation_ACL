module tb;
    logic clk=0,rst_n=0,vld_in=0;logic [7:0] A=0,B=0;wire [15:0] rl,dl;wire [7:0] rm,dm;wire rv,dv;integer errors=0,samples=0,i,n;
    always #5 clk=~clk;RefModule r(.*,.lcm_out(rl),.mcd_out(rm),.vld_out(rv));TopModule d(.*,.lcm_out(dl),.mcd_out(dm),.vld_out(dv));
    task check;begin @(posedge clk);#1;samples=samples+1;if({rl,rm,rv}!=={dl,dm,dv})errors=errors+1;end endtask
    initial begin check();@(negedge clk);rst_n=1;
        for(i=0;i<70;i=i+1)begin A=$urandom_range(1,100);B=$urandom_range(1,100);vld_in=1;check();@(negedge clk);vld_in=0;n=0;while(!rv&&n<1000)begin check();@(negedge clk);n=n+1;end check();@(negedge clk);end
    end
    initial begin wait(samples >= 1212); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

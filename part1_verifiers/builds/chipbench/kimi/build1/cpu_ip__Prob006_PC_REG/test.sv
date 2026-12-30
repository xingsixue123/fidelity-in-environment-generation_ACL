module tb;
    logic clk=0,rst=1,flush=0,branch_flag_i=0;logic [5:0] stall=0;logic [31:0] new_pc=0,branch_target_address_i=0;
    wire [31:0] rp,dp;wire rc,dc;integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.*,.pc(rp),.ce(rc));TopModule d(.*,.pc(dp),.ce(dc));
    task check;begin @(posedge clk);#1;samples=samples+1;if({rp,rc}!=={dp,dc})errors=errors+1;end endtask
    initial begin
        check();check();rst=0;check();
        for(i=0;i<500;i=i+1)begin
            @(negedge clk);stall=$urandom;flush=($urandom%7)==0;branch_flag_i=($urandom%4)==0;
            new_pc=$urandom;branch_target_address_i=$urandom;rst=(i%113)==0;check();
        end
        @(negedge clk);rst=0;stall=1;flush=1;new_pc=32'h1234;check();
    end
    initial begin wait(samples >= 504); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

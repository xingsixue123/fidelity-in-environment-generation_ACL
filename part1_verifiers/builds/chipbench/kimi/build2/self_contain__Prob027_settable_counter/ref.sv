module RefModule(input logic clk,rst_n,set,input logic [3:0] set_num,output logic zero,output logic [3:0] number);
    logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin count<=0;number<=0;zero<=0;end
        else begin number<=count;zero<=(count==0);if(set)count<=set_num;else count<=count+1'b1;end
    end
endmodule

module RefModule(input clk,rst_n,set,input[3:0]set_num,output logic zero,output logic[3:0]number);
    logic[3:0]counter;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin counter<=0;number<=0;zero<=0;end
        else begin number<=counter;zero<=(counter==0);if(set)counter<=set_num;else counter<=counter+1;end
    end
endmodule

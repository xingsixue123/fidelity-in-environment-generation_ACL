module RefModule(input clk,rst_n,mode,output logic[3:0]number,output logic zero);
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin number<=0;zero<=0;end
        else begin
            zero<=(number==0);
            if(mode)number<=(number==9)?0:number+1;
            else number<=(number==0)?9:number-1;
        end
    end
endmodule

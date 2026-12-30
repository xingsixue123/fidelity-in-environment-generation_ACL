module RefModule(input clk,rst_n,valid_a,data_a,output reg ready_a,valid_b,output reg [5:0] data_b);
    reg [5:0] shift_reg;
    reg [2:0] count;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin ready_a<=0;valid_b<=0;data_b<=0;shift_reg<=0;count<=0;end
        else begin
            ready_a<=1;valid_b<=0;
            if(valid_a&&ready_a)begin
                shift_reg<={data_a,shift_reg[5:1]};
                if(count==5)begin data_b<={data_a,shift_reg[5:1]};valid_b<=1;count<=0;end
                else count<=count+1;
            end
        end
    end
endmodule

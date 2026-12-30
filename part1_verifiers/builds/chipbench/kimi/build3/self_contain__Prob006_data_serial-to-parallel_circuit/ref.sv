module RefModule(input clk,rst_n,valid_a,data_a,output logic ready_a,valid_b,
                 output logic [5:0] data_b);
    logic [2:0] count;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin ready_a<=0;valid_b<=0;data_b<=0;count<=0;end
        else begin
            ready_a<=1;valid_b<=0;
            if(valid_a&&ready_a)begin
                if(count==5)begin data_b<={data_a,data_b[4:0]};valid_b<=1;count<=0;end
                else begin data_b[count]<=data_a;count<=count+1;end
            end
        end
    end
endmodule

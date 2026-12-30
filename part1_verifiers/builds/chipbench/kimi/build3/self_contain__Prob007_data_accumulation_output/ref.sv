module RefModule(input clk,rst_n,input [7:0] data_in,input valid_a,ready_b,
    output logic ready_a,valid_b,output logic [9:0] data_out);
    logic [1:0] count;logic [9:0] sum;
    always_comb ready_a=rst_n&&!(valid_b&&!ready_b);
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin valid_b<=0;data_out<=0;count<=0;sum<=0;end
        else begin
            if(valid_b&&ready_b)valid_b<=0;
            if(valid_a&&ready_a)begin
                if(count==0)begin sum<=data_in;data_out<=data_in;end
                else begin sum<=sum+data_in;data_out<=sum+data_in;end
                if(count==3)begin valid_b<=1;count<=0;end
                else count<=count+1;
            end
        end
    end
endmodule

module RefModule(input logic clk,rst_n,input logic [7:0] data_in,input logic valid_a,ready_b,output logic ready_a,valid_b,output logic [9:0] data_out);
    logic [1:0] count;
    always_comb ready_a=rst_n&&!(valid_b&&!ready_b);
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_b<=0;data_out<=0;count<=0;end
        else begin
            if(valid_b&&ready_b)valid_b<=0;
            if(valid_a&&ready_a)begin
                if(count==0)data_out<=data_in;else data_out<=data_out+data_in;
                if(count==3)begin count<=0;valid_b<=1;end else count<=count+1'b1;
            end
        end
    end
endmodule

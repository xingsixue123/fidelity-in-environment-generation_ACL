module RefModule(input logic clk,rst_n,valid_a,data_a,output logic ready_a,valid_b,output logic [5:0] data_b);
    logic [2:0] count;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin ready_a<=0;valid_b<=0;data_b<=0;count<=0;end
        else begin
            ready_a<=1;valid_b<=0;
            if(valid_a&&ready_a)begin
                data_b[count]<=data_a;
                if(count==5)begin count<=0;valid_b<=1;end else count<=count+1'b1;
            end
        end
    end
endmodule

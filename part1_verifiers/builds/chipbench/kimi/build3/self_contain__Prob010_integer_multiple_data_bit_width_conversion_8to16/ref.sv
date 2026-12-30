module RefModule(input clk,rst_n,valid_in,input [7:0] data_in,
                 output logic valid_out,output logic [15:0] data_out);
    logic pending;logic [7:0] first_byte;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin valid_out<=0;data_out<=0;pending<=0;first_byte<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                if(pending)begin data_out<={first_byte,data_in};valid_out<=1;pending<=0;end
                else begin first_byte<=data_in;pending<=1;end
            end
        end
    end
endmodule

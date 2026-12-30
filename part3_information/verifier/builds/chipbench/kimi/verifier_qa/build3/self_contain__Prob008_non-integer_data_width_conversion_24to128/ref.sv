module RefModule(input clk,rst_n,valid_in,input [23:0] data_in,
    output reg valid_out,output reg [127:0] data_out);
    reg [127:0] shift_reg;
    reg [3:0] count;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_out<=0;data_out<=0;shift_reg<=0;count<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                shift_reg<={shift_reg[103:0],data_in};
                case(count)
                    5:begin data_out<={shift_reg[119:0],data_in[23:16]};valid_out<=1;end
                    10:begin data_out<={shift_reg[111:0],data_in[23:8]};valid_out<=1;end
                    15:begin data_out<={shift_reg[103:0],data_in};valid_out<=1;end
                    default:begin end
                endcase
                count<=count+1;
            end
        end
    end
endmodule

module RefModule(input clk,rst_n,valid_in,input [23:0] data_in,
                 output logic valid_out,output logic [127:0] data_out);
    logic [3:0] count;logic [119:0] accumulated;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin valid_out<=0;data_out<=0;count<=0;accumulated<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                accumulated<={accumulated[95:0],data_in};count<=count+1;
                case(count)
                    5:begin data_out<={accumulated,data_in[23:16]};valid_out<=1;end
                    10:begin data_out<={accumulated[111:0],data_in[23:8]};valid_out<=1;end
                    15:begin data_out<={accumulated[103:0],data_in};valid_out<=1;end
                    default:begin end
                endcase
            end
        end
    end
endmodule

module RefModule(input logic clk,rst_n,valid_in,input logic [23:0] data_in,output logic valid_out,output logic [127:0] data_out);
    logic [127:0] stream;logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_out<=0;data_out<=0;stream<=0;count<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                stream<={stream[103:0],data_in};count<=count+1'b1;
                case(count)
                    5:begin data_out<={stream[119:0],data_in[23:16]};valid_out<=1;end
                    10:begin data_out<={stream[111:0],data_in[23:8]};valid_out<=1;end
                    15:begin data_out<={stream[103:0],data_in};valid_out<=1;end
                    default:;
                endcase
            end
        end
    end
endmodule

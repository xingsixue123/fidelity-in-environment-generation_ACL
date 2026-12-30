module RefModule(input logic clk,rst_n,valid_in,input logic [23:0] data_in,output logic valid_out,output logic [127:0] data_out);
    logic [127:0] shifted;logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin shifted<=0;count<=0;valid_out<=0;data_out<=0;end else begin
            valid_out<=0;
            if(valid_in)begin
                shifted<={shifted[103:0],data_in};
                case(count)
                    5:begin data_out<={shifted[119:0],data_in[23:16]};valid_out<=1;end
                    10:begin data_out<={shifted[111:0],data_in[23:8]};valid_out<=1;end
                    15:begin data_out<={shifted[103:0],data_in};valid_out<=1;end
                    default:begin end
                endcase
                count<=count+1'b1;
            end
        end
    end
endmodule

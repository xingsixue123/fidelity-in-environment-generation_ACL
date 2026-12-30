module RefModule(input logic clk,rst_n,valid_in,input logic [7:0] data_in,output logic valid_out,output logic [11:0] data_out);
    logic [1:0] count;logic [7:0] first_byte;logic [3:0] second_low;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin count<=0;first_byte<=0;second_low<=0;valid_out<=0;data_out<=0;end else begin
            valid_out<=0;if(valid_in)case(count)
                0:begin first_byte<=data_in;count<=1;end
                1:begin data_out<={first_byte,data_in[7:4]};second_low<=data_in[3:0];valid_out<=1;count<=2;end
                default:begin data_out<={second_low,data_in};valid_out<=1;count<=0;end
            endcase
        end
    end
endmodule

module RefModule(input clk,rst_n,valid_in,input [7:0] data_in,
    output reg valid_out,output reg [11:0] data_out);
    reg [7:0] first_byte,second_byte;
    reg [1:0] count;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_out<=0;data_out<=0;first_byte<=0;second_byte<=0;count<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                case(count)
                    0:first_byte<=data_in;
                    1:begin second_byte<=data_in;data_out<={first_byte,data_in[7:4]};valid_out<=1;end
                    default:begin data_out<={second_byte[3:0],data_in};valid_out<=1;end
                endcase
                if(count==2)count<=0;else count<=count+1;
            end
        end
    end
endmodule

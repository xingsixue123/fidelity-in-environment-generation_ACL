module RefModule(input clk,rst_n,valid_in,input [7:0] data_in,
    output reg valid_out,output reg [15:0] data_out);
    reg [7:0] first_byte;
    reg have_first;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_out<=0;data_out<=0;first_byte<=0;have_first<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                if(have_first)begin data_out<={first_byte,data_in};valid_out<=1;have_first<=0;end
                else begin first_byte<=data_in;have_first<=1;end
            end
        end
    end
endmodule

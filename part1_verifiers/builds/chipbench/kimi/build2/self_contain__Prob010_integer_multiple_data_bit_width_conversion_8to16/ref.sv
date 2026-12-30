module RefModule(input logic clk,rst_n,valid_in,input logic [7:0] data_in,output logic valid_out,output logic [15:0] data_out);
    logic have_first;logic [7:0] first_byte;
    always_ff @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin valid_out<=0;data_out<=0;have_first<=0;first_byte<=0;end
        else begin valid_out<=0;if(valid_in)begin
            if(!have_first)begin first_byte<=data_in;have_first<=1;end
            else begin data_out<={first_byte,data_in};valid_out<=1;have_first<=0;end
        end end
    end
endmodule

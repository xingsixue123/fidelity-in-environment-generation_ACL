module RefModule(input clk,rst_n,valid_in,input [7:0] data_in,
                 output logic valid_out,output logic [11:0] data_out);
    logic [1:0] count;logic [7:0] first_byte,second_byte;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin valid_out<=0;data_out<=0;count<=0;first_byte<=0;second_byte<=0;end
        else begin
            valid_out<=0;
            if(valid_in)begin
                if(count==0)begin first_byte<=data_in;count<=1;end
                else if(count==1)begin second_byte<=data_in;data_out<={first_byte,data_in[7:4]};valid_out<=1;count<=2;end
                else begin data_out<={second_byte[3:0],data_in};valid_out<=1;count<=0;end
            end
        end
    end
endmodule

module RefModule(input clk,input rst_n,input valid_in,input [7:0] data_in,output logic valid_out,output logic [15:0] data_out);
  logic [7:0] first; logic count;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin valid_out<=0;data_out<=0;first<=0;count<=0; end
    else begin
      valid_out<=0;
      if(valid_in) begin
        if(count==0) first<=data_in;
        else begin data_out<={first,data_in}; valid_out<=1; end
        count<=~count;
      end
    end
  end
endmodule

module RefModule(input clk,input rst_n,input valid_in,input [23:0] data_in,output logic valid_out,output logic [127:0] data_out);
  logic [127:0] shift; logic [3:0] count;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin valid_out<=0;data_out<=0;shift<=0;count<=0; end
    else begin
      valid_out<=0;
      if(valid_in) begin
        shift<={shift[103:0],data_in};
        count<=(count==15)?0:count+1;
        if(count==5 || count==10 || count==15) begin data_out<={shift[103:0],data_in}; valid_out<=1; end
      end
    end
  end
endmodule

module RefModule(input clk,input rst_n,input valid_in,input [7:0] data_in,output logic valid_out,output logic [11:0] data_out);
  logic [7:0] first,second; logic [1:0] count;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin valid_out<=0;data_out<=0;first<=0;second<=0;count<=0; end
    else begin
      valid_out<=0;
      if(valid_in) begin
        if(count==0) first<=data_in;
        else if(count==1) begin second<=data_in; data_out<={first,data_in[7:4]}; valid_out<=1; end
        else begin data_out<={second[3:0],data_in}; valid_out<=1; end
        count<=(count==2)?0:count+1;
      end
    end
  end
endmodule

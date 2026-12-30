module RefModule(input clk,input rst_n,input valid_a,input data_a,output logic ready_a,output logic valid_b,output logic [5:0] data_b);
  logic [2:0] count;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin ready_a<=0; valid_b<=0; data_b<=0; count<=0; end
    else begin
      ready_a<=1;
      valid_b<=0;
      if(ready_a && valid_a) begin
        data_b<={data_a,data_b[4:0]};
        count<=(count==5)?0:count+1;
        if(count==5) valid_b<=1;
      end
    end
  end
endmodule

module RefModule(input clk,input rst_n,input set,input [3:0] set_num,output logic zero,output logic [3:0] number);
  logic [3:0] count;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin count<=0;number<=0;zero<=0; end
    else begin
      count <= set ? set_num : ((count==4'hf)?4'h0:count+4'd1);
      number<=count; zero<=(count==0);
    end
  end
endmodule

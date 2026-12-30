module RefModule(input clk,input rst_n,input read_en,input write_en,input [7:0] read_addr,input [7:0] write_addr,input [3:0] write_data,output logic [3:0] read_data);
  logic [3:0] mem[0:7];
  initial begin mem[0]=0;mem[1]=0;mem[2]=0;mem[3]=0;mem[4]=0;mem[5]=0;mem[6]=0;mem[7]=0; end
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) read_data<=0;
    else begin
      if(write_en) mem[write_addr[2:0]]<=write_data;
      if(read_en) read_data<=mem[read_addr[2:0]];
    end
  end
endmodule

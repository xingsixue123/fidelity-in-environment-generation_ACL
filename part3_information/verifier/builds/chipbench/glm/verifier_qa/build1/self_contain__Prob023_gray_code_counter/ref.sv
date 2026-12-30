module RefModule(input clk,input rst_n,output logic [3:0] gray_out);
  logic tick;
  function automatic [3:0] gray_to_bin(input [3:0] g);
    gray_to_bin = {g[3],g[3]^g[2],g[3]^g[2]^g[1],g[3]^g[2]^g[1]^g[0]};
  endfunction
  function automatic [3:0] bin_to_gray(input [3:0] b);
    bin_to_gray = b ^ (b>>1);
  endfunction
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin gray_out<=4'b0; tick<=0; end
    else begin
      if(tick==1) gray_out<=bin_to_gray(gray_to_bin(gray_out)+4'd1);
      tick<=~tick;
    end
  end
endmodule

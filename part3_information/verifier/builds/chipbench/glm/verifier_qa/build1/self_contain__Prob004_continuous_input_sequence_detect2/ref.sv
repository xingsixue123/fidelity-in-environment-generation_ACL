module RefModule(input clk,input rst_n,input data,input data_valid,output logic match);
  logic [2:0] state;
  localparam [2:0] S0=0,S1=1,S2=2,S3=3,ACCEPT=4;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin state<=S0; match<=0; end
    else begin
      match<=(state==ACCEPT);
      if(!data_valid) state<=S0;
      else case(state)
        S0: state<=data ? S0:S1;
        S1: state<=data ? S2:S1;
        S2: state<=data ? S3:S1;
        S3: state<=data ? S3:ACCEPT;
        default: state<=data ? S0:S1;
      endcase
    end
  end
endmodule

module RefModule(input clk,input rst,input data,output logic flag);
  logic [2:0] state;
  localparam [2:0] S0=0,S1=1,S2=2,S3=3,ACCEPT=4;
  always @(posedge clk or negedge rst) begin
    if(!rst) begin state<=S0; flag<=0; end
    else begin
      flag<=(state==ACCEPT);
      case(state)
        S0: state<=data?S1:S0;
        S1: state<=data?S2:S1;
        S2: state<=data?S3:S1;
        S3: state<=data?ACCEPT:S1;
        default: state<=data?S1:S1;
      endcase
    end
  end
endmodule

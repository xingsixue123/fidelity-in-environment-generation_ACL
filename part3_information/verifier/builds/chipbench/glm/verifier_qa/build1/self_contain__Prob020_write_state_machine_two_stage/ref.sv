module RefModule(input clk,input rst,input data,output logic flag);
  logic [2:0] state;
  localparam [2:0] S0=0,S1=1,S2=2,S3=3,S4=4;
  always @(posedge clk or negedge rst) begin
    if(!rst) begin state<=S0; flag<=0; end
    else begin
      flag<=(state==S4);
      case(state)
        S0: state<=data?S1:S0;
        S1: state<=data?S2:S1;
        S2: state<=data?S3:S2;
        S3: state<=data?S4:S3;
        default: state<=data?S1:S0;
      endcase
    end
  end
endmodule

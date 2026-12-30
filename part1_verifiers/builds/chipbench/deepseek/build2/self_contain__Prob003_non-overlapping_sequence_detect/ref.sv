module RefModule (
  input clk,
  input rst_n,
  input data,
  output reg match,
  output reg not_match
);
  localparam [3:0] G0=4'd0, G1=4'd1, G2=4'd2, G3=4'd3, G4=4'd4, G5=4'd5;
  localparam [3:0] F1=4'd6, F2=4'd7, F3=4'd8, F4=4'd9, F5=4'd10;
  localparam [3:0] MATCH=4'd11, FAIL=4'd12;
  reg [3:0] state;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) state <= G0;
    else begin
      case (state)
        G0: state <= data ? F1 : G1;
        G1: state <= data ? G2 : F2;
        G2: state <= data ? G3 : F3;
        G3: state <= data ? G4 : F4;
        G4: state <= data ? F5 : G5;
        G5: state <= data ? FAIL : MATCH;
        F1: state <= F2;
        F2: state <= F3;
        F3: state <= F4;
        F4: state <= F5;
        F5: state <= FAIL;
        MATCH: state <= data ? F1 : G1;
        FAIL:  state <= data ? F1 : G1;
        default: state <= G0;
      endcase
    end
  end

  always @(*) begin
    match     = (rst_n != 0) && (state == MATCH);
    not_match = (rst_n != 0) && (state == FAIL);
  end
endmodule
